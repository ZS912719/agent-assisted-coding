"""A workstation-wide process lock, independent of database transactions."""

import hashlib
import os
import tempfile
from contextlib import contextmanager
from functools import wraps
from pathlib import Path


@contextmanager
def workstation_lock(location):
    key = hashlib.sha256(str(location).encode()).hexdigest()
    path = Path(tempfile.gettempdir()) / f"agent-knowledge-{key}.lock"
    with path.open("a+b") as handle:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            if path.stat().st_size == 0:
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)


def serialized(method):
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        with workstation_lock(self.store.location):
            return method(self, *args, **kwargs)
    return wrapped
