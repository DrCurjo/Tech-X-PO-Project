from http.server import BaseHTTPRequestHandler, HTTPServer
from arduino.router_bridge import Bridge

'''

This file should be on the Arduino UNO q.

'''

HOST = "0.0.0.0"
PORT = 8081

bridge = Bridge()
bridge.connect(timeout=5)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Triggered when server.py runs init_arduino_connection()
        print("Done.")
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")

    def do_POST(self):
        if self.path.startswith("/move/"):
            command = self.path.removeprefix("/move/")
            bridge.notify("move", command)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")


print(f"Listening on {HOST}:{PORT}...")
HTTPServer((HOST, PORT), Handler).serve_forever()