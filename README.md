# Padel Scoreboard

A portable padel scoreboard for a Raspberry Pi Zero 2 W and a 64×32 HUB75 RGB matrix. Award points with two Bluetooth clickers or a phone browser. The Pi keeps score, tracks service and restores the match after a restart.

<a href="hardware/enclosure/scoreboard.jpg"><img src="hardware/enclosure/scoreboard.jpg" width="360" alt="The finished scoreboard with its LED matrix mounted in the red v2 enclosure and two Bluetooth clickers in front"></a>

The [v2 enclosure](hardware/enclosure/README.md) was printed on a Bambu Lab A1. The builder confirmed that all components fit. See the [OpenSCAD source](hardware/enclosure/padel_scoreboard_enclosure_v2.scad) and [two-plate layout, print settings and parts list](hardware/enclosure/README.md#export-and-arrange-the-four-parts).

![Simulated LED display showing Blue serving with advantage and leading three games to two](docs/display.svg)

The white dot marks the serving team. Large characters show points and smaller digits show games. This example comes from the same renderer used by the physical panel.

**v0.1.0** includes the desktop simulator and a tested Raspberry Pi display worker. The app serves its own assets. The server defaults to loopback.

## Pi startup

The [startup and recovery guide](docs/startup.md) covers the installed scoreboard, display and shutdown services, manual testing, logs and rollback. The services use the existing private match, PIN and team assignments. The phone listener follows the network selector. Only run a manual launcher after stopping the service.

The owner verified manual service startup, scoring and Undo, one clicker disconnecting and reconnecting to the correct team, and the panel clearing on stop. Both services exited successfully without restarts. The worker reported 30% saved brightness, 11-bit PWM and a 150 Hz cap.

Automatic startup is enabled on the Pi. After a supervised home reboot, the owner confirmed that the matrix and phone worked without a manual launch and both clickers reconnected automatically. The scoreboard and display services became active about 23 seconds after boot, ahead of the network selector. A later check confirmed one unprivileged display worker, zero service restarts, both assigned inputs and an HTTP response on the home address. An off-site cold boot and court-range testing remain open.

After the owner adjusted brightness and refreshed the phone page, the app reported 40%. The owner then confirmed that the installed shutdown service displayed BYE, cleared the physical matrix and powered off the Pi. The next cold boot will check that the 40% setting persists.

## Manual home release for rollback

Start [the manual launcher](deploy/board.py) with `~/board1/run` at the Pi keyboard as the normal user. Authorize the display and shutdown helper locally. Open the printed address on your phone over trusted home Wi-Fi and sign in with the existing PIN. Check both team indicators and the saved score. Set brightness to 40% for the calibrated indoor setting. The native worker caps refresh at 150 Hz.

This release has no session timer. It uses the existing private match, PIN hash and clicker assignments in `~/pin1` and the verified native worker in `~/live40`. Keep both directories. Scores and brightness changes persist. Ctrl+C stops the app and releases the panel and clickers while leaving the Pi on. To power off instead, use the phone control below. Launch only one version at a time. This release requires manual startup and home Wi-Fi.

## Shut down from the phone

With shutdown enabled, sign in and tap **Shut Down Scoreboard** below **Sign out**. Confirm to stop scoring. Each accepted change is already saved with its undo history. If the score changed since the phone last updated, review it and confirm again. A successful request shows **BYE** for three seconds and clears the display. The phone reports the request only. Wait for the Pi to finish shutting down before disconnecting power. A blank panel or lost Wi-Fi cannot confirm that. The panel has a separate supply.

To preview with an initialized local database, run `.venv/bin/python -m scoreboard.main --simulate-shutdown`. Choose **Simulate Shutdown**. Restart the app and reload the page to resume scoring. The preview never calls the power service.

**Manual home test.** The isolated Pi release uses a [console launcher](deploy/pin_console.py) at `~/pin1/run`. Start it from the Pi keyboard as the normal user. On first use, choose a unique PIN and repeat it. The launcher keeps the PIN hash and match in a private database in that release. It prompts for local sudo authorization to run a temporary helper. The web app runs unprivileged and communicates with the helper over a private socket pair. Use the printed home address on your phone within ten minutes. Ctrl+C cancels before confirmation. This test leaves the matrix off and starts nothing at boot.

**Installed shutdown service.** Shutdown is off by default in the desktop app. The Pi service uses `--allow-shutdown` with a dedicated [socket](deploy/padel-poweroff.socket) and [service](deploy/padel-poweroff@.service). The root-owned [helper](deploy/poweroff.py) lives at `/usr/local/libexec/padel-poweroff.py`. Only the scoreboard service should receive the supplementary group `padel-power`. Any process in that group can request poweroff. The web server remains unprivileged. The helper accepts one fixed request and schedules a system shutdown six seconds later. If the reply is ambiguous, scoring locks until restart. Check the Pi locally before taking further action. Leave shutdown disabled in disposable trials.

The owner confirmed PIN sign-in, scoring, cancellation and successful phone-triggered Pi shutdown on home Wi-Fi. After powering the Pi back on and manually starting the app, the owner signed in with the same PIN, recovered the previous score and used Undo. Local tests also covered access checks, lost replies and display clearing.

In a separate home Wi-Fi test, the [combined launcher](deploy/pin_matrix.py) at `~/pin1/matrix` used the saved match and PIN with the native display worker. The Pi had its usual supply and the panel ran on the 5 V/3 A power bank. The owner confirmed that scores and Undo matched the phone, colors and serving dot were correct, and the panel was steady. The physical matrix showed **BYE**, went blank and the Pi shut down. This manual test had a 180-second window. Permanent service operation remains untested.

## Bluetooth clickers · pairing verified

Two AB Shutter3 remotes paired with the Pi and connected simultaneously on home Wi-Fi. Both advertise the same name. The Pi distinguished their Bluetooth identities even when the Linux input numbers swapped after reconnecting in reverse order. The owner isolated each remote in turn to verify the physical labels. The corrected Blue and Orange assignments are stored privately on the Pi in `~/pin1/clickers.json`. Keep that file out of Git.

Both buttons on both remotes sent the same volume-up key (115). The observed taps and holds each produced one press and release. Either button uses the same controls.

- **Tap and release** in under 1.5 seconds to award one point to your team.
- **Hold for at least 1.5 seconds and release** to undo the last point, only if your team won it. A longer hold still triggers just one action. If there is no point to undo, the other team scored last, or the score changed while you held the button, nothing happens.
- **Undo on the phone** works for either team and restores the score immediately. A successful clicker undo shows **UNDO** for 1.2 seconds before the restored score returns.

The regular app accepts `--clickers /path/to/clickers.json` with a private file owned by the app user. It checks Bluetooth identity on each connection, ignores held repeats and filters presses less than 120 ms apart per remote. This interval is provisional. The operator sees connection status for each team. A clicker can score during an active match even while the phone is disconnected. Use one method to award each point.

In the 180-second home Wi-Fi trial at `~/click1/run`, the owner confirmed both teams scored and Undo worked with the phone and power-bank matrix. The worker requested a clear after 18 frame changes and exited successfully. The trial uses a disposable PIN and match, omits shutdown and leaves the Pi running. The separate `~/pin1/matrix` release retains shutdown and the saved match without clicker support.

In the combined home release on the regular matrix adapter, the owner confirmed that Orange could not undo Blue’s point, Blue could undo it, and scoring and phone Undo still worked past three minutes. The panel showed BYE and cleared before the Pi shut down. The exact 1.5-second boundary was tested in simulation. Rapid presses, sleep/wake, hotspot coexistence and court range still need physical verification.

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

Open [the scoreboard](http://localhost:8080) on the same computer. Sign in with the four-digit operator PIN you chose during initialization, select the first server and start a match. Leading zeros work. Use **Point Blue**, **Point Orange** and **Undo last point** to play.

Existing databases keep their passphrase until you change it. With the server stopped, run `.venv/bin/python -m scoreboard.main --set-pin` from the project root, using the same `--db` path if customized. Enter the new PIN twice at the private prompts, then start the server again. This preserves the match and undo history. The hotspot password stays separate.

Use a unique scoreboard PIN on a trusted network. Four digits allow only 10,000 combinations, and local HTTP is unencrypted. The app stores a salted hash and limits login attempts after five failures within a minute. Anyone signed in can control scoring and request shutdown when enabled.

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

- Verify a cold boot outside home Wi-Fi range and resilience to network loss
- Test the two remotes during rapid presses, sleep/wake, hotspot use and court play
- Exercise crash recovery and controlled power interruption on backed-up test media
- Verify portable runtime, enclosure, QR labels and outdoor visibility at court

## License

[MIT](LICENSE). The external matrix library and other dependencies retain their own licenses.
