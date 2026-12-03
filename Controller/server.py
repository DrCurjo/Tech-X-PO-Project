import socket
import urllib.request

'''

To install cloudflared on the Arduino UNO q, run:
curl -L --output cloudflared.deb https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-arm64.deb
sudo dpkg -i cloudflared.deb
rm cloudflared.deb

Make sure everything is on the same network.

To run everything:

1. Upload the "Button.ino" onto the Arduino.
2. Run "wifi_bridge.py" on the Arduino.
3. In a separate Arduino Terminal window, run "cloudflared tunnel --url http://localhost:8080".
4. Copy the link generated and paste it in ARDUINO_URL on server.py.
5. Run server.py. It should automatically connect to to the arduino.
6. Run "cloudflared tunnel --url http://localhost:8080" on the computer running server.py in the terminal.
7. Visiting the link generated allows the device to press buttons and an led should turn off. (Note: the buttons on the webpage are kind of buggy, so if the
led isn't changing, check server.py for if any buttons are being recorded as held when they aren't and press the button.)

'''

HOST = "localhost"
PORT = 8080
ARDUINO_URL = "https://lucas-buy-notebook-easy.trycloudflare.com"  # Replace with UNO Q's cloudflared URL
TIMEOUT = 100
HTML_PATH = "Remote.html"
CSS_PATH = "Remote.css"


def create_socket(host: str = HOST, port: int = PORT) -> socket.socket:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    sock.bind((host, port))

    sock.listen(1)

    sock.settimeout(TIMEOUT)

    return sock


def init_arduino_connection() -> bool:
    """Verify the Arduino UNO Q cloudflared URL is reachable."""
    try:
        with urllib.request.urlopen(ARDUINO_URL, timeout=5) as res:
            res.read()
        print(f"Connected to Arduino at {ARDUINO_URL}.")
        return True
    except Exception as exc:
        print(f"Could not reach Arduino at {ARDUINO_URL}: {exc}")
        return False


def send_to_arduino(command: str) -> None:
    """Send a command to the Arduino UNO Q over its cloudflared URL."""
    url = f"{ARDUINO_URL.rstrip('/')}/move/{command}"
    req = urllib.request.Request(url, method="POST", data=b"")
    try:
        with urllib.request.urlopen(req, timeout=2) as res:
            res.read()
    except Exception as exc:
        print(f"Failed to send '{command}' to Arduino: {exc}")


def receive(sock: socket.socket) -> bool:
    try:
        conn, addr = sock.accept()
    except (TimeoutError or KeyboardInterrupt):
        print("Connection Interrupted.")

        return False
    with conn:
        print(f"Connected by {addr}")

        data = conn.recv(4096)

        if data:
            conn.sendall(parse(data))

    return True


AXIS = {
    "up": "vertical",
    "down": "vertical",
    "left": "horizontal",
    "right": "horizontal",
}

pressed_buttons: set[str] = set()
held_buttons: list[str] = []
orthogonal_locked: bool = False


def is_orthogonal(buttons: set[str]) -> bool:
    """Return True if at most 2 buttons are pressed and none share an axis."""
    axes = {AXIS[btn] for btn in buttons}
    return len(axes) == len(buttons)


def handle_move(direction: str, action: str) -> None:
    """Track held buttons, clearing the queue if non-orthogonal until all are released."""
    global orthogonal_locked

    if action == "down":
        pressed_buttons.add(direction)
    elif action == "up":
        pressed_buttons.discard(direction)

    print(f"Pressed buttons: {sorted(pressed_buttons)}")

    if not is_orthogonal(pressed_buttons):
        held_buttons.clear()
        orthogonal_locked = True
        print("Non-orthogonal buttons detected!")
        send_to_arduino("stop")
        return

    if orthogonal_locked:
        if not pressed_buttons:
            orthogonal_locked = False
            print("All buttons released. Resuming normal tracking.")
        return

    if action == "down" and direction not in held_buttons:
        held_buttons.append(direction)
    elif action == "up" and direction in held_buttons:
        held_buttons.remove(direction)

    print(f"Held buttons: {held_buttons}")
    send_to_arduino(",".join(held_buttons) if held_buttons else "stop")


def response(status: str, content_type: str, body: bytes) -> bytes:
    """Build a minimal HTTP/1.1 response."""
    headers = (
        f"HTTP/1.1 {status}\r\n"
        f"Content-Type: {content_type}\r\n"
        f"Content-Length: {len(body)}\r\n"
        "Connection: close\r\n"
        "\r\n"
    ).encode("utf-8")

    return headers + body


def html_response() -> bytes:
    """Return an HTTP 200 response with Remote.html."""
    body = open(HTML_PATH, "rb").read()

    return response("200 OK", "text/html; charset=utf-8", body)


def css_response() -> bytes:
    """Return an HTTP 200 response with Remote.css."""
    body = open(CSS_PATH, "rb").read()

    return response("200 OK", "text/css; charset=utf-8", body)


def move_response(move_path: str) -> bytes:
    """Handle a /move/<direction>/<action> request and return 200 OK or 400 Bad Request."""
    parts = move_path.split("/")
    if len(parts) == 2:
        direction, action = parts
        if direction in ("up", "down", "left", "right") and action in ("down", "up"):
            handle_move(direction, action)

            return response("200 OK", "text/plain; charset=utf-8", b"OK")

    return bad_request_response()


def bad_request_response() -> bytes:
    """Return an HTTP 400 Bad Request response."""
    return response("400 Bad Request", "text/plain; charset=utf-8", b"Invalid direction")


def not_found_response() -> bytes:
    """Return an HTTP 404 Not Found response."""
    return response("404 Not Found", "text/plain; charset=utf-8", b"Not Found")


def parse(request_data: bytes) -> bytes:
    """Determine which response to send for an incoming HTTP request."""
    request_line = request_data.decode("utf-8", errors="replace").splitlines()[0]

    parts = request_line.split()

    path = parts[1] if len(parts) >= 2 else "/"

    if path in ("/", "/Remote.html"):
        return html_response()

    if path == "/Remote.css":
        return css_response()

    if path.startswith("/move/"):
        print(path.removeprefix("/move/"))
        return move_response(path.removeprefix("/move/"))

    return not_found_response()


def main() -> None:
    """Check the Arduino cloudflared URL and serve the remote webpage."""
    init_arduino_connection()
    server_sock = create_socket()

    print("Listening on port 8080.")

    while receive(server_sock):
        pass


if __name__ == "__main__":
    main()

