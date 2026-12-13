# Padel Scoreboard

A portable padel scoreboard for a Raspberry Pi Zero 2 W and a 64×32 HUB75 RGB matrix. Award a point to Blue or Orange in a browser. The Pi keeps score, tracks service and restores the match after a restart.

![Simulated LED display showing Blue serving with advantage and leading three games to two](docs/display.svg)

The white dot marks the serving team. Large characters show points and smaller digits show games. This example comes from the same renderer used by the physical panel.

**v0.1.0** includes a desktop simulator and a tested Raspberry Pi display worker. The app serves its own assets and works without internet after installation. The web server currently listens on loopback only. Direct phone access, automatic Wi-Fi hotspot fallback and Bluetooth clickers are planned.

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
