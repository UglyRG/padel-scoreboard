# Padel Scoreboard

A portable padel scoreboard for a Raspberry Pi Zero 2 W and a 64×32 HUB75 RGB matrix. Award a point to Blue or Orange in a browser. The Pi keeps score, tracks service and restores the match after a restart.

![Simulated LED display showing Blue serving with advantage and leading three games to two](docs/display.svg)

The white dot marks the serving team. Large characters show points and smaller digits show games. This example comes from the same renderer used by the physical panel.

**v0.1.0** includes the desktop simulator and a tested Raspberry Pi display worker. The app serves its own assets. The server defaults to loopback.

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
