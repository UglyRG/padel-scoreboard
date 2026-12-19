# Padel Scoreboard

A portable padel scoreboard for a Raspberry Pi Zero 2 W and a 64×32 HUB75 RGB matrix. Award a point to Blue or Orange in a browser. The Pi keeps score, tracks service and restores the match after a restart.

![Simulated LED display showing Blue serving with advantage and leading three games to two](docs/display.svg)

The white dot marks the serving team. Large characters show points and smaller digits show games. This example comes from the same renderer used by the physical panel.

**v0.1.0** includes the desktop simulator and a tested Raspberry Pi display worker. The app serves its own assets. The server defaults to loopback.

## Portable power check · 19 December 2026

The matrix started on a dedicated power bank with the Pi on its usual separate supply. The owner saw all colors and scores, then the panel cleared. The owner reported low brightness and mild but clearly visible flicker even on stationary images. The 18-second test used 5–10% brightness. This short startup test did not measure voltage under load or battery runtime.

In a second test, the matrix held one score at 30% for 30 seconds and cleared. The owner reported a brighter image with less flicker overall than in the first test, but flicker increased during the hold. The two tests used different image sequences. Repeating the stationary 30% test with the regular adapter produced similar flicker that also increased over time. The effect occurred on both supplies. Its cause remains unknown.

In a 60-second stationary adapter test, the owner saw increasing flicker and repeated slight dimming and brightening while the brightness setting stayed at 30%. Median driver refresh was 205.4 Hz in both the first and last ten seconds. Six of 11,803 readings fell below 150 Hz. Pi temperature stayed between 34.9 and 36.5 °C with no reported throttling. The timing data did not show a sustained slowdown.

A temporary [150 Hz refresh limit](https://github.com/hzeller/rpi-rgb-led-matrix#misc-options) narrowed the observed driver range from 143.3–206.5 Hz to 149.0–150.0 Hz on the same stationary score. All six 10-second windows had a median of 150.0 Hz. The owner reported adequate brightness and improvement, with brief horizontal white lines still flashing at varying heights. The cause remains open. The installed display defaults remain unchanged.

The owner observed no visible flicker in a 30-second repeat of the original rotating C++ demo at 20% brightness and GPIO slowdown 2. Content, brightness and driver settings differed from the scoreboard test. The active pulse mode was not verified.

In a 60-second stationary test, the native demo displayed the calibrated AD–40 scoreboard at 20% brightness, 11-bit PWM and slowdown 2. The owner saw no white lines or flicker but noticed slight pulse-like brightness dips and preferred 30% brightness. The driver was allowed to use hardware pulsing. The test did not isolate which setting made the difference.

Repeating the same native test at 30% produced a brighter image. The owner still noticed slight pulsing and confirmed the panel cleared and the temporary frame was removed.

In a 60-second repeat of the original two-line text example at 30%, the owner saw slight brightness fluctuations toward the end. The same symptom occurred with the native stationary scoreboard.

Adding only a 150 Hz refresh limit to the native 30% scoreboard test produced a steady image throughout the 60-second hold. The owner found it slightly dim and confirmed clearing and temporary image removal. The next comparison increased brightness.

**Preferred stationary setting on the adapter and power bank.** Raising only brightness to 40% with the 150 Hz cap, 11-bit PWM and GPIO slowdown 2 gave a steady, sufficiently bright image for the full 60 seconds. The owner confirmed panel blanking and frame removal. With the matrix alone on the power bank and the Pi powered separately, the owner found the same 60-second test just as bright and steady. The panel cleared and the temporary image was removed. Battery runtime remains unmeasured.

### Live native panel

**The 180-second phone and LED trial passed on 19 December 2026.** The matrix ran from the dedicated bank and the Pi used its own supply. The operator confirmed that the scores matched the phone, the panel stayed steady and bright enough, and it cleared at the end. The worker reported 40% brightness, 11-bit PWM and a 150 Hz cap at startup, then 97 frame changes. Home Wi-Fi returned automatically. The temporary match, socket and worker copy were removed. The test did not measure battery endurance or court visibility.

After home recovery, the trial launcher tried to name the next server for a completed match and raised a reporting error. The corrected [summary](scoreboard/summary.py) shows the winner and set scores. Checks on the Pi passed for either winner, an idle scoreboard and a fresh match. The physical trial was not repeated for this reporting fix.

The first launcher stopped before switching networks because the Pi blocks execution from `/run`. The successful launcher used a temporary root-owned executable under `/usr/local/lib` and removed it once the first frame was acknowledged. Mount protections were unchanged.

The optional `--native-panel` profile initializes a new match database at 40% and caps phone and physical output at 40%. Existing databases retain their saved settings. Use the same flag with `--display-socket` when serving. The original Python worker uses a separate 30% profile. Keep the web app unprivileged.

The [native worker](deploy/padel-native.cc) initializes the 64×32 matrix with hardware pulsing allowed, 11-bit PWM, GPIO slowdown 2 and a 150 Hz cap. It drops privileges before connecting to the private Unix socket, validates each brightness byte and 2,048 palette indices, swaps on vertical sync and acknowledges the first frame. The panel-specific color correction happens once in the worker. Use only a verified root-owned executable for hardware initialization. There is no permanent display service yet.

For a separately authorized build on the Pi, use the installed matrix library and compile as an ordinary user. The check below reads a synthetic frame without initializing hardware and should report 6,144 RGB bytes.

```sh
mkdir -p .local
lib="$HOME/rpi-rgb-led-matrix"
g++ -std=c++17 -O2 -I"$lib/include" deploy/padel-native.cc "$lib/lib/librgbmatrix.a" -lrt -lm -lpthread -latomic -o .local/padel-native
"$HOME/ledmatrix/.venv/bin/python" -B -c 'import sys; sys.stdout.buffer.write(bytes([40])+bytes(2048))' | .local/padel-native --check | wc -c
```

## Phase 4 progress · 18 December 2026

**Phone control and the physical LED panel passed a combined indoor trial.** The owner scored over the Pi’s own hotspot and confirmed that the LED scores, team colors and serving dot matched play. Slight flicker during score changes remained within the previously accepted exception. The panel went blank after home Wi-Fi returned. This was a timed test with a disposable match.

**Earlier browser-only trial.** On the saved PADEL-SCORE network the owner signed in on an iPhone, scored two games, tested undo and signed out. The Pi recorded one station connection and one address acknowledgement. The LED panel was off. The three-minute timer restored home Wi-Fi, SSH worked at the reserved home address, and the trial server and disposable match were removed from use.

Home recovery succeeded in all nine supervised switches. The court profile uses WPA2-Personal with CCMP and protected management frames disabled. This reduces protection against forged disconnects. The home profile was unchanged. The earlier temporary comparison supported simultaneous iPhone and Android connections. The [Wi-Fi investigation](docs/wifi-diagnosis.md) explains the compatibility evidence and limitations.

**Automatic Wi-Fi selection passed a supervised reboot at home.** SSH reconnected at the reserved address, the selector published the home address and hotspot DHCP stayed off. The Pi gives the trusted home network 30 seconds from the first usable Wi-Fi observation to obtain a private IPv4 address. Otherwise it attempts to start PADEL-SCORE. Once selected, the mode stays fixed until reboot or an explicit operator switch. The web app and LED worker still require separate startup.

**One-phone trial.** The owner confirmed that the printed codes joined PADEL-SCORE and opened the page, and that the score returned in the same tab after Wi-Fi came back. A second phone is optional. The Pi recorded one station connection and one lease acknowledgement, so a second association was not independently confirmed.

The [network guide](docs/network.md) covers setup, radio checks and rollback. Two home rehearsals simulated a missing trusted profile. The real hotspot started and DHCP became active after 34.5 and 33.7 seconds from selector launch. Both trials returned to home automatically. Off-site and internet-isolated home cold boots, physical network loss during play, Bluetooth coexistence and final enclosure tests remain open.

**Mac resilience tests passed.** Chrome locked scoring while offline and reconnected with the score intact. A retry after a dropped response counted the point once. A separate loopback test accepted a local point with the HTTP listener closed, then showed it and allowed undo after reconnecting.

For private Wi-Fi and scoreboard QR labels, see [Print the court labels](docs/network.md#print-the-court-labels). The Mac tool generates two sizes on A4 and checks that each code decodes before saving. Keep the sheet private.

## Try it without hardware

Use Python 3.13 on macOS or Linux. Run these commands from the project root.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m scoreboard.main --init
.venv/bin/python -m scoreboard.main
```

Open [the scoreboard](http://localhost:8080) on the same computer. Sign in with the passphrase you chose during initialization, select the first server and start a match. Use **Point Blue**, **Point Orange** and **Undo last point** to play.

Run `--init` only once. It refuses to overwrite an existing database. To resume, run the last command again. Stop the server with Ctrl+C. Keep the private `.local/` directory out of version control.

For a quick in-memory demo, run `python3.13 -m scoreboard.mock` in a true-color terminal at least 128 columns wide. Enter `b`, `o`, `u` or `q` for Blue, Orange, undo or quit.

## Match rules

| Setting | Default | Option |
| --- | --- | --- |
| Format | Best of three sets | Single set |
| Deuce | Advantage until a team wins by two points | Golden point |
| Tie-break trigger | 7–7 games | 6–6 games |
| Tie-break scoring | First to seven points, win by two | Fixed |

At 6–6 the default rules allow an 8–6 finish or a tie-break at 7–7 for an 8–7 set. You can shorten the current set in the browser. At 6–6, change the trigger before the next point to start the tie-break immediately. The app rejects changes that would discard play.

Service alternates after each regular game. During a tie-break it switches after the first point and then every two points. Undo restores the previous rally, including service and game, set or match transitions. Starting a new match requires confirmation and clears the previous undo history.

## Hardware and tests

The [hardware and architecture guide](docs/hardware.md) covers the panel, optional matrix bindings, display commands and indoor test results. The web app can run by itself.

```sh
.venv/bin/python -m unittest -v
.venv/bin/python -m tests.server_trial
```

The second command needs port 8080 free. It runs the real server twice with a disposable match to check persistence, retry handling and undo. Neither command drives GPIO. For an optional browser check, install Node.js, Google Chrome and the Playwright package, then run `node tests/browser.cjs` from the project root.

## Roadmap

- Home-network phone controls and automatic password-protected Wi-Fi fallback
- Two independently identified Bluetooth scoring remotes
- Automatic startup, recovery and safe shutdown
- Printed QR codes, enclosure, portable power and court trials

## License

[MIT](LICENSE). The external matrix library and other dependencies retain their own licenses.
