"""Send only brightness and palette indices to a local display worker."""
from contextlib import contextmanager
import os
import socket
from threading import Event, Thread

from .display import render
from .hub75 import LIMIT


NATIVE_LIMIT = 40


def packet(state, limit=LIMIT):
    frame = render(state["match"], state["elapsed"], state["previous"])
    return bytes([min(limit, state["brightness"])]) + b"".join(frame)


def publish(listener, owner, stop, native, ready):
    while not stop.is_set():
        try:
            client, _ = listener.accept()
        except TimeoutError:
            continue
        with client:
            try:
                if native:
                    ready.clear()
                    client.settimeout(3)
                    client.sendall(packet(owner.read(), NATIVE_LIMIT))
                    if client.recv(1) != b"R":
                        continue
                    ready.set()
                client.settimeout(0.5)
                while not stop.is_set():
                    client.sendall(packet(owner.read(), NATIVE_LIMIT if native else LIMIT))
                    stop.wait(0.1)
            except OSError:
                continue
            finally:
                ready.clear()


@contextmanager
def display_feed(path, owner, *, native=False):
    if path is None:
        yield
        return
    directory = path.parent.stat()
    if directory.st_uid != os.getuid() or directory.st_mode & 0o077:
        raise PermissionError("Use a private socket directory (0700)")
    stop = Event()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        listener.bind(str(path))
        try:
            path.chmod(0o600)
            listener.listen(1)
            listener.settimeout(0.25)
            ready = Event()
            worker = Thread(target=publish, args=(listener, owner, stop, native, ready), daemon=True)
            worker.start()
            try:
                yield ready
            finally:
                stop.set()
                worker.join()
        finally:
            path.unlink(missing_ok=True)
