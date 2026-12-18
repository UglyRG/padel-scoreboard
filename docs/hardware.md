# Hardware and architecture

## Reference setup

The tested build uses a Raspberry Pi Zero 2 W, 32-bit Raspberry Pi OS Trixie, Python 3.13 and a [Waveshare 64×32 P2.5 panel](https://www.waveshare.com/wiki/RGB-Matrix-P2.5-64x32) with a HUB75 input. It uses a single panel with the regular GPIO mapping.

Check the panel revision, connector orientation, common ground and supply polarity before powering the hardware. Disconnect both supplies before changing wiring. Power the panel separately from the Pi GPIO header. Follow the [matrix library wiring guide](https://github.com/hzeller/rpi-rgb-led-matrix/blob/master/wiring.md) for your hardware. Battery runtime and outdoor legibility have not been established.

## Data flow

1. Flask and Waitress serve the browser interface on loopback by default. The [Wi-Fi option](network.md) follows the selected private address. Viewing is read-only until login. Keep control traffic private because local HTTP is unencrypted.
2. A single owner serializes actions. The pure Python match engine produces immutable snapshots. SQLite commits state, undo history and the event receipt together. A retried action with the same event ID returns its original revision. A stale command is rejected.
3. The optional display feed sends a brightness byte and 2,048 palette indices over a private Unix socket. The independent panel worker owns one matrix, skips identical frames and swaps completed canvases on vertical sync. If the panel worker stops, browser scoring remains available.

## Connect a prepared display

First follow the [application setup](../README.md#try-it-without-hardware) through initialization. Use a Pi with working [rgbmatrix Python bindings](https://github.com/hzeller/rpi-rgb-led-matrix/tree/master/bindings/python) and GPIO access for an unprivileged user. The web environment does not need these bindings. Use a separate interpreter for the panel if needed.

From the project directory, create the per-user directory used for the display lock. The app uses the private directory created during initialization for its socket.

```sh
mkdir -p "$HOME/ledmatrix"
.venv/bin/python -m scoreboard.main --display-socket "$PWD/.local/panel.sock"
```

In a second terminal in the same project directory, use the Python interpreter that imports rgbmatrix. With the panel connected, powered and ready for output, run the following command.

```sh
python3.13 -m scoreboard.hub75 --socket "$PWD/.local/panel.sock"
```

If your panel interchanges green and blue, add `--swap-green-blue` to the worker command. The reference panel needed this flag. The correction affects only physical pixels. Stop the worker with Ctrl+C before changing modes. The separate `--smoke` mode replaces `--socket PATH` and runs nine two-second diagnostic patterns at 5–10% brightness before requesting a clear.

## What was observed

The Pi hosted scoring, storage and the browser server alongside the physical display. Indoor trials used 30% brightness, 8-bit PWM, GPIO slowdown 2, software pulsing and a temporary real-time scheduling allowance. The ordinary commands above do not grant scheduling privileges. Timing and visual results can differ between machines.

| Trial | Result |
| --- | --- |
| Primary colors | Red, green, blue and white input appeared red, blue, green and white. Swapping green and blue at output restored the team colors. |
| Live scoring | Undo, repeated deuce, advantage, game win and service change worked. Reopening the disposable database restored the 1–0 game score. |
| Corrected live panel | Median driver refresh was 189.6 Hz. Slight flicker remained visible. |
| Stationary versus changing score | The stationary score was steady. The observer saw slight flicker during score changes and accepted it for this milestone. |

Reported refresh rates describe driver timing. They do not measure light output. The panel output is currently capped at 30% during commissioning. These trials did not establish performance with a hotspot, Bluetooth remotes or a portable power supply.
