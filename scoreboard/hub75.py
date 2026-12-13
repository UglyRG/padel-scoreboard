"""One GPIO owner. Imports the native driver only on explicit hardware use."""
import argparse
import fcntl
import os
from pathlib import Path
import signal
import socket
from threading import Event

from .display import PALETTE, render
from .engine import Match

COLORS = tuple(tuple(bytes.fromhex(c[1:])) for c in PALETTE)
SIZE = 64 * 32
LIMIT = 30  # Indoor commissioning limit until power and brightness are validated.


def open_panel(brightness):
    from rgbmatrix import RGBMatrix, RGBMatrixOptions
    options = RGBMatrixOptions()
    options.rows = 32
    options.cols = 64
    options.chain_length = options.parallel = 1
    options.hardware_mapping = "regular"
    options.gpio_slowdown = 2
    options.pwm_bits = 8
    options.brightness = brightness
    # Use /dev/gpiomem without elevated access to the PWM registers.
    options.disable_hardware_pulsing = True
    return RGBMatrix(options=options)


class Panel:
    def __init__(self, matrix, *, swap_green_blue=False):
        self.matrix = matrix
        self.swap_green_blue = swap_green_blue
        self.back = matrix.CreateFrameCanvas()
        self.last = None

    def draw(self, pixels, brightness, palette=COLORS):
        if len(pixels) != SIZE or max(pixels) >= len(palette) or not 1 <= brightness <= LIMIT:
            raise ValueError("Invalid panel frame")
        key = (pixels, brightness, palette)
        if key == self.last:
            return
        if self.swap_green_blue:
            palette = tuple((r, b, g) for r, g, b in palette)
        self.matrix.brightness = brightness
        self.back.Clear()
        for i, index in enumerate(pixels):
            if index:
                self.back.SetPixel(i % 64, i // 64, *palette[index])
        self.back = self.matrix.SwapOnVSync(self.back)
        self.last = key


def patterns():
    for name, rgb in (("red", (255, 0, 0)), ("green", (0, 255, 0)), ("blue", (0, 0, 255))):
        yield name, bytes([1])*SIZE, 10, (COLORS[0], rgb)
    for name, top in (("upper half blue", True), ("lower half orange", False)):
        yield name, (bytes([1 if top else 0])*1024 + bytes([0 if top else 2])*1024), 10, COLORS
    for level in (5, 10):
        yield f"READY {level}%", b"".join(render(None)), level, COLORS
    for name, match in (
        ("Blue serving, AD–40, games 3–2", Match(1, games=(3, 2), points=(4, 3))),
        ("Orange serving, 10–10, games 7–7", Match(1, games=(7, 7), points=(10, 10))),
    ):
        yield name, b"".join(render(match)), 10, COLORS


def smoke(panel, stop):
    for name, pixels, level, palette in patterns():
        if stop.is_set():
            break
        panel.draw(pixels, level, palette)
        print(name, flush=True)
        stop.wait(2)


def live(panel, stop, path):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(2)
        client.connect(str(path))
        pending = bytearray()
        while not stop.is_set():
            chunk = client.recv(SIZE + 1 - len(pending))
            if not chunk:
                return
            pending.extend(chunk)
            if len(pending) == SIZE + 1:
                panel.draw(bytes(pending[1:]), pending[0])
                pending.clear()


def run(smoke_test, path, stop, *, swap_green_blue=False):
    matrix = open_panel(10 if smoke_test else LIMIT)
    try:
        panel = Panel(matrix, swap_green_blue=swap_green_blue)
        if smoke_test:
            smoke(panel, stop)
        else:
            live(panel, stop, path)
    finally:
        matrix.Clear()
        print("Panel clear requested", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--swap-green-blue", action="store_true",
                        help="Swap green and blue only at the physical panel output")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--smoke", action="store_true")
    mode.add_argument("--socket", type=Path)
    args = parser.parse_args()
    if os.geteuid() == 0:
        parser.error("Use an unprivileged account")
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, lambda *_: stop.set())
    # Lock the shared project directory across release folders, without a lock file.
    fd = os.open(Path.home() / "ledmatrix", os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(args.smoke, args.socket, stop, swap_green_blue=args.swap_green_blue)
    finally:
        os.close(fd)


if __name__ == "__main__":
    main()
