"""State store interface: a locked transaction yielding a mutable JSON document."""
import fcntl
import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path


def atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as out:
        try:
            out.write(content)
            out.flush()
            os.fsync(out.fileno())
            out.close()
            os.replace(out.name, path)
        finally:
            Path(out.name).unlink(missing_ok=True)


class JsonStore:
    def __init__(self, directory):
        self.directory = Path(directory)

    @contextmanager
    def transaction(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        with (self.directory / "state.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            path = self.directory / "state.json"
            state = json.loads(path.read_text()) if path.exists() else {}
            yield state
            atomic(path, json.dumps(state, allow_nan=False))
