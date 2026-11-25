"""One single-threaded HTTP replica, fixed CPU work for each request."""
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/work":
            self.send_error(404)
            return
        hashlib.pbkdf2_hmac("sha256", b"replay", b"fixed", 20000)
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args):
        pass


class Server(HTTPServer):
    request_queue_size = 128


if __name__ == "__main__":
    Server(("0.0.0.0", 8080), Handler).serve_forever()
