# Pi startup and recovery

The installed Pi uses the existing home or court network selector. Scoring can run before Wi-Fi is ready. The web listener follows the selector's short-lived address lease. The input reader watches for the two enrolled remotes even if Bluetooth starts late.

The [scoreboard unit](../deploy/padel-scoreboard.service) runs as the normal Pi account with input and shutdown access. It uses the app in `~/board1`, the existing virtual environment, and private files in `~/pin1`. The [display unit](../deploy/padel-display.service) waits for the private frame socket and starts a verified root-owned native binary. It drops privileges before processing frames. The panel and shutdown socket follow the scoreboard service. Only the scoreboard service is enabled for boot.

## Operator controls

Keep the original separate supplies and common ground. Do not change powered wiring. After startup, look for the saved score or READY. On the trusted home network open the Pi's current address on port 8080. At court join PADEL-SCORE and open [the court app](http://10.42.0.1:8080). Sign in and check the score, brightness and team indicators. If a clicker is asleep, switch it off and on and wait for its indicator in the app before scoring. The brightness cap is 40%. The app remembers the operator's last setting.

Use **Shut Down Scoreboard** on the phone and confirm. If the phone is unavailable, the local Pi command is `sudo systemctl poweroff`. Wait for shutdown to finish before disconnecting the supplies. Loss of the network or a blank panel alone does not confirm shutdown.

## Console checks

```sh
systemctl is-enabled padel-scoreboard.service
systemctl status --no-pager padel-scoreboard.service padel-display.service padel-poweroff.socket
journalctl -b -u padel-scoreboard.service -u padel-display.service -u padel-poweroff.socket --no-pager
vcgencmd get_throttled
```

To stop or start manually, use one of the following. Stop the service before using any older launcher. Stopping leaves the Pi running and does not change boot enablement.

```sh
sudo systemctl stop padel-scoreboard.service
sudo systemctl start padel-scoreboard.service
```

If only the panel fails, check logs and power first. After addressing the cause, use `sudo systemctl restart padel-display.service` while scoring is running. If the match cannot be restored, stop and investigate the existing database. Never reinitialize it as a recovery step.

## Provisioning for this Pi

The [setup tool](../deploy/startup.py) targets the verified paths and hashes for this Pi. It refuses to overwrite installed files. The reviewed installer is already staged at `~/start2/setup.py`. Do not use the earlier start1 draft. On a fresh checkout, build the setup script on the Mac before transferring it with the four unit files from deploy to a new private directory.

```sh
.venv/bin/python -c 'from deploy.startup import build; print(build(),end="")' > .local/setup.py
```

Only after separate provisioning and hardware approval, use the staged directory on the Pi. Skip installation if already installed. The manual test runs until Enter is pressed. It uses the saved match. It must pass before enabling boot.

```sh
/usr/bin/python3 -IB ~/start2/setup.py check
sudo /usr/bin/python3 -IB ~/start2/setup.py install
sudo /usr/bin/python3 -IB ~/start2/setup.py test
```

After separate boot approval, `sudo systemctl enable padel-scoreboard.service` applies to future boots. Save work before a supervised reboot.

## Rollback

Run `sudo systemctl disable --now padel-scoreboard.service` to stop the stack and disable future launches. Verify the three units are inactive. This leaves Wi-Fi selection and the saved match untouched. For complete removal of the disabled startup components after approval, run `sudo /usr/bin/python3 -IB ~/start2/setup.py remove`. This checks the installed hashes and group membership first. Keep the existing app, private data, native binary and launchers.

If startup prevents console access, the existing `PADEL.OFF` boot-partition marker also prevents the new app and panel units from starting. It also suppresses the network selector. See the [network recovery guide](network.md) before using it.
