
import asyncio
import json
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import websockets

from arduino.app_utils import App, Bridge

HOST = "0.0.0.0"
WS_PORT = 8765
HTTP_PORT = 8080

BASE_DIR = Path(__file__).parent
clients = set()

state = {
    "armed": False,
    "left": 0,
    "right": 0,
    "connected": False,
    "battery": None,
    "temperature": None
}

state_lock = threading.Lock()
last_command = time.monotonic()


def motor_command(left, right):
    """Send motor commands to the STM32."""
    left = max(-255, min(255, int(left)))
    right = max(-255, min(255, int(right)))

    Bridge.call(
        "set_motor_command",
        left,
        right,
        timeout=2
    )

    with state_lock:
        state["left"] = left
        state["right"] = right


def stop_robot():
    global last_command

    try:
        motor_command(0, 0)
    except Exception as error:
        print("Motor stop error:", error)

    with state_lock:
        state["armed"] = False

    last_command = time.monotonic()


async def send_json(websocket, data):
    await websocket.send(json.dumps(data))


async def broadcast(data):
    if not clients:
        return

    message = json.dumps(data)

    await asyncio.gather(
        *(client.send(message) for client in list(clients)),
        return_exceptions=True
    )


async def handle_client(websocket):
    global last_command

    clients.add(websocket)

    # Disarm whenever a new dashboard connects.
    stop_robot()

    try:
        await send_json(websocket, {
            "type": "status",
            **state
        })

        async for raw_message in websocket:
            try:
                message = json.loads(raw_message)
            except json.JSONDecodeError:
                continue

            message_type = message.get("type")

            if message_type == "arm":
                enabled = bool(message.get("enabled"))

                if enabled:
                    with state_lock:
                        state["armed"] = True

                    last_command = time.monotonic()

                else:
                    stop_robot()

                await send_json(websocket, {
                    "type": "status",
                    **state
                })

            elif message_type == "drive":
                with state_lock:
                    armed = state["armed"]

                if not armed:
                    continue

                left = message.get("left", 0)
                right = message.get("right", 0)

                if type(left) not in (int, float):
                    continue

                if type(right) not in (int, float):
                    continue

                if abs(left) > 255 or abs(right) > 255:
                    continue

                await asyncio.to_thread(
                    motor_command,
                    left,
                    right
                )

                last_command = time.monotonic()

            elif message_type == "stop":
                await asyncio.to_thread(motor_command, 0, 0)
                last_command = time.monotonic()
    
    except websockets.ConnectionClosed:
        pass

    finally:
        clients.discard(websocket)

        # A disconnected dashboard must never leave
        # the robot moving.
        stop_robot()


async def telemetry_loop():
    while True:
        with state_lock:
            telemetry = {
                "type": "telemetry",
                **state,
                "uptime": round(time.monotonic(), 1)
            }

        await broadcast(telemetry)
        await asyncio.sleep(0.25)


async def websocket_main():
    async with websockets.serve(
        handle_client,
        HOST,
        WS_PORT,
        ping_interval=20,
        ping_timeout=10,
        max_size=4096
    ):
        print(f"WebSocket listening on port {WS_PORT}")

        await telemetry_loop()


def run_http_server():
    class DashboardHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(
                *args,
                directory=str(BASE_DIR / "assets"),
                **kwargs
            )

    server = ThreadingHTTPServer(
        (HOST, HTTP_PORT),
        DashboardHandler
    )

    print(f"Dashboard HTTP port: {HTTP_PORT}")
    server.serve_forever()


def watchdog():
    """Linux-side secondary watchdog."""
    global last_command

    while True:
        time.sleep(0.1)

        with state_lock:
            armed = state["armed"]
            moving = state["left"] != 0 or state["right"] != 0

        if armed and moving and time.monotonic() - last_command > 0.5:
            stop_robot()


def start_websocket():
    asyncio.run(websocket_main())


if __name__ == "__main__":

    threading.Thread(
        target=run_http_server,
        daemon=True
    ).start()

    threading.Thread(
        target=start_websocket,
        daemon=True
    ).start()

    threading.Thread(
        target=watchdog,
        daemon=True
    ).start()

    print("Robot networking services starting...")

    # Starts the UNO Q Bridge runtime.
    App.run()
