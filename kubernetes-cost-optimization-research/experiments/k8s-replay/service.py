"""Single service process, one fixed CPU job per arrival; cgroup v2."""
import hashlib
import json
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore

INSTANCE = uuid.uuid4().hex
WORK_SLOTS = BoundedSemaphore(4)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/work":
            if not WORK_SLOTS.acquire(blocking=False):
                self.send_error(503, "CPU workers busy")
                return
            try:
                hashlib.pbkdf2_hmac("sha256", b"replay", b"fixed", 100000)
            finally:
                WORK_SLOTS.release()
            body = b"ok"
        elif self.path == "/stat":
            body = json.dumps([INSTANCE, Path("/sys/fs/cgroup/cpu.stat").read_text()]).encode()
        elif self.path == "/ready":
            body = b"ok"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
