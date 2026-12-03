
import asyncio
import json
import threading
import time
import signal
import atexit

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import websockets

from arduino.app_utils import App, Bridge

# CONFIGURATION 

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

# Shutdown management
shutdown_event = threading.Event()
cleanup_lock = threading.Lock()
cleanup_started = False

# Resource references
http_server = None

http_thread = None
hotspot_thread = None
websocket_thread = None
watchdog_thread = None

# WebSocket event loop
ws_loop = None
ws_shutdown_event = None


# MOTOR CONTROL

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
    """Disarm robot and stop both motors."""

    global last_command

    try:
        motor_command(0, 0)

    except Exception as error:
        print("Motor stop error:", error)

    with state_lock:
        state["armed"] = False

    last_command = time.monotonic()

# WEBSOCKET COMMUNICATION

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

    with state_lock:
        current_state = dict(state)

    try:
        await send_json(websocket, {
            "type": "status",
            **current_state
        })

        async for raw_message in websocket:

            try:
                message = json.loads(raw_message)

            except json.JSONDecodeError:
                continue

            message_type = message.get("type")

            # ARM / DISARM
            if message_type == "arm":

                enabled = bool(message.get("enabled"))

                if enabled:
                    with state_lock:
                        state["armed"] = True

                    last_command = time.monotonic()

                else:
                    stop_robot()

                with state_lock:
                    current_state = dict(state)

                await send_json(websocket, {
                    "type": "status",
                    **current_state
                })

            # DRIVE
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

            # STOP
            elif message_type == "stop":

                await asyncio.to_thread(
                    motor_command,
                    0,
                    0
                )

                last_command = time.monotonic()

    except websockets.ConnectionClosed:
        pass

    finally:

        clients.discard(websocket)

        # A disconnected dashboard must never leave
        # the robot moving.
        stop_robot()
async def telemetry_loop():

    while not shutdown_event.is_set():

        with state_lock:
            telemetry = {
                "type": "telemetry",
                **state,
                "uptime": round(time.monotonic(), 1)
            }

        await broadcast(telemetry)

        await asyncio.sleep(0.25)

async def websocket_main():

    global ws_loop, ws_shutdown_event

    ws_loop = asyncio.get_running_loop()
    ws_shutdown_event = asyncio.Event()

    async with websockets.serve(
        handle_client,
        HOST,
        WS_PORT,
        ping_interval=20,
        ping_timeout=10,
        max_size=4096
    ) as server:

        print(f"WebSocket listening on port {WS_PORT}")

        telemetry_task = asyncio.create_task(
            telemetry_loop()
        )

        try:
            await ws_shutdown_event.wait()

        finally:

            print("Closing WebSocket connections...")

            # Disconnect dashboard clients.
            await asyncio.gather(
                *(
                    client.close(
                        code=1001,
                        reason="Robot shutting down"
                    )
                    for client in list(clients)
                ),
                return_exceptions=True
            )

            # Stop telemetry.
            telemetry_task.cancel()

            await asyncio.gather(
                telemetry_task,
                return_exceptions=True
            )

            server.close()
            await server.wait_closed()

            print("WebSocket server closed.")


def start_websocket():

    asyncio.run(websocket_main())


def run_http_server():

    global http_server

    class DashboardHandler(SimpleHTTPRequestHandler):

        def __init__(self, *args, **kwargs):

            super().__init__(
                *args,
                directory=str(BASE_DIR / "assets"),
                **kwargs
            )

    http_server = ThreadingHTTPServer(
        (HOST, HTTP_PORT),
        DashboardHandler
    )

    print(f"Dashboard HTTP port: {HTTP_PORT}")

    try:
        http_server.serve_forever()

    finally:
        http_server.server_close()
        print("HTTP server closed.")


def watchdog():
    """Linux-side secondary motor watchdog."""

    global last_command

    while not shutdown_event.wait(0.1):

        with state_lock:

            armed = state["armed"]

            moving = (
                state["left"] != 0
                or state["right"] != 0
            )

        if (
            armed
            and moving
            and time.monotonic() - last_command > 0.5
        ):

            print("Watchdog timeout! Stopping robot.")

            stop_robot()

def cleanup():

    global cleanup_started

    with cleanup_lock:

        if cleanup_started:
            return

        cleanup_started = True

    print("\n========== ROBOT SHUTDOWN ==========")

    # Signal background threads.
    shutdown_event.set()

    # 1. Stop robot motors.
    print("[1/5] Stopping motors...")

    stop_robot()

    # 2. Stop WebSocket server.
    print("[2/5] Closing WebSocket server...")

    if (
        ws_loop
        and ws_shutdown_event
        and ws_loop.is_running()
    ):

        ws_loop.call_soon_threadsafe(
            ws_shutdown_event.set
        )

    # 3. Stop HTTP server.
    print("[3/5] Closing HTTP server...")

    if http_server:

        try:
            http_server.shutdown()

        except Exception as error:
            print("HTTP shutdown error:", error)

    # 4. Stop hotspot.
    print("[4/5] Stopping Wi-Fi hotspot...")


    # 5. Wait for background threads.
    print("[5/5] Waiting for background threads...")

    current_thread = threading.current_thread()

    threads = (
        websocket_thread,
        http_thread,
        hotspot_thread,
        watchdog_thread
    )

    for thread in threads:

        if (
            thread
            and thread.is_alive()
            and thread is not current_thread
        ):

            thread.join(timeout=3)

    print("========== SHUTDOWN COMPLETE ==========")

def handle_shutdown(signum, frame):

    print(f"\nReceived shutdown signal: {signum}")

    cleanup()

    raise SystemExit(0)

if __name__ == "__main__":

    # Register shutdown handlers.
    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)

    # Fallback cleanup for normal Python exit.
    atexit.register(cleanup)

    print("Robot networking services starting...")

    try:

        # Start HTTP dashboard.
        http_thread = threading.Thread(
            target=run_http_server,
            name="HTTP",
            daemon=True
        )
        http_thread.start()

        # Start WebSocket server.
        websocket_thread = threading.Thread(
            target=start_websocket,
            name="WebSocket",
            daemon=True
        )
        websocket_thread.start()

        # Start motor watchdog.
        watchdog_thread = threading.Thread(
            target=watchdog,
            name="Watchdog",
            daemon=True
        )
        watchdog_thread.start()

        print("All networking services started.")

        # Start Arduino UNO Q Bridge runtime.
        App.run()

    except KeyboardInterrupt:

        print("Keyboard interrupt received.")

    except Exception as error:

        print("Application error:", error)

    finally:

        cleanup()
