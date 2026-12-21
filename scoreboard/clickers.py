"""Optional Linux input for two explicitly enrolled Bluetooth shutters."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import select
import sqlite3
import stat
import struct
from threading import Event, Thread
import time

from .engine import TEAMS
from .owner import Conflict

KEY_VOLUMEUP = 115
DEBOUNCE = 0.12
HOLD_US = 1_500_000
EVENT = struct.Struct("@llHHi")


def mapping(path):
    with path.open() as file:
        meta = os.fstat(file.fileno())
        if not stat.S_ISREG(meta.st_mode) or meta.st_uid != os.getuid() or meta.st_mode & 0o077:
            raise ValueError("Use a private clicker file owned by the app user")
        data = json.load(file)
    if not isinstance(data, dict) or set(data) != set(TEAMS) or not all(
            isinstance(v, str) and re.fullmatch(r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", v)
            for v in data.values()):
        raise ValueError("Expected one Bluetooth identity for each team")
    result = {data[name].upper(): team for team, name in enumerate(TEAMS)}
    if len(result) != 2:
        raise ValueError("Clickers must be distinct")
    return result


class Button:
    def __init__(self):
        self.down = None
        self.last = float("-inf")

    def edge(self, code, value, stamp):
        """Return (start, undo) once on release. Repeats never reset the timer."""
        if code != KEY_VOLUMEUP:
            return None
        if value == 1 and self.down is None and stamp - self.last >= DEBOUNCE:
            self.down = self.last = stamp
        elif value == 0 and self.down is not None:
            start, self.down = self.down, None
            if stamp >= start:
                return start, round((stamp - start) * 1_000_000) >= HOLD_US
        return None


def discover(teams, root=Path("/sys/class/input")):
    for node in root.glob("event[0-9]*"):
        device = node / "device"
        try:
            if (device / "id/bustype").read_text().strip() != "0005":
                continue
            identity = (device / "uniq").read_text().strip().upper()
        except (OSError, UnicodeError):
            continue
        if identity in teams:
            yield teams[identity], identity, Path("/dev/input") / node.name


def connect(path, identity):
    # Linux input.h on the Pi. Recheck the open fd in case event numbers changed.
    from fcntl import ioctl
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        bus = ioctl(fd, 0x80084502, bytes(8))  # EVIOCGID
        uniq = ioctl(fd, 0x80404508, bytes(64)).split(b"\0")[0]
        if struct.unpack_from("H", bus)[0] != 5 or uniq.upper() != identity.encode():
            raise OSError("Clicker identity changed")
        ioctl(fd, 0x400445A0, struct.pack("i", time.CLOCK_MONOTONIC))  # EVIOCSCLOCKID
        ioctl(fd, 0x40044590, 1)  # EVIOCGRAB, released on close
        return fd
    except BaseException:
        os.close(fd)
        raise


def read_edges(fd, button):
    data = os.read(fd, EVENT.size * 64)
    if not data or len(data) % EVENT.size:
        raise OSError("Disconnected")
    for sec, usec, kind, code, value in EVENT.iter_unpack(data):
        if kind == 0 and code == 3:  # SYN_DROPPED
            raise BufferError
        stamp = sec + usec / 1_000_000
        if kind == 1:
            gesture = button.edge(code, value, stamp)
            if gesture is not None:
                yield stamp, *gesture


class Reader:
    def __init__(self, owner, teams):
        self.owner = owner
        self.teams = teams
        self.stop = Event()
        self.connected = ()
        self.warning = False

    def status(self):
        return dict(connected=self.connected, warning=self.warning)

    def run(self):
        opened = {}
        next_scan = 0
        try:
            while not self.stop.is_set():
                if len(opened) < 2 and time.monotonic() >= next_scan:
                    next_scan = time.monotonic() + 0.35
                    for team, identity, path in discover(self.teams):
                        if team in self.connected:
                            continue
                        try:
                            fd = connect(path, identity)
                        except OSError:
                            continue
                        opened[fd] = team, Button()
                        self.connected = tuple(t for t, _ in opened.values())
                ready, _, _ = select.select(list(opened), [], [], 0.1)
                presses = []
                for fd in ready:
                    team, button = opened[fd]
                    try:
                        batch = list(read_edges(fd, button))
                    except (OSError, BufferError) as exc:
                        if isinstance(exc, BufferError):
                            self.warning = True
                        os.close(fd)
                        del opened[fd]
                        self.connected = tuple(t for t, _ in opened.values())
                    else:
                        presses.extend((stamp, team, start, undo) for stamp, start, undo in batch)
                for stamp, team, start, undo in sorted(presses):
                    if not 0 <= time.monotonic() - stamp <= 2:
                        self.warning = True
                        continue
                    try:
                        self.owner.click(team, start, undo=undo)
                    except (sqlite3.Error, Conflict, ValueError):
                        self.warning = True
        finally:
            self.connected = ()
            for fd in opened:
                os.close(fd)


@contextmanager
def clicker_input(owner, path):
    if path is None:
        yield None
        return
    reader = Reader(owner, mapping(path))
    thread = Thread(target=reader.run, name="clickers", daemon=True)
    thread.start()
    try:
        yield reader.status
    finally:
        reader.stop.set()
        thread.join()
