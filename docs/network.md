# Phase 4 · Standalone Wi-Fi

**18 December 2026.** The owner enabled automatic selection from the local console. SSH confirmed only the selector was enabled, all five units were inactive and the home lease was unchanged. The recovery timer is for supervised trials only.

On the subsequent supervised home reboot, NetworkManager became active at 42.62 seconds of uptime, the selector at 42.66 and Wi-Fi at 44.39. The selector recorded home mode and refreshed the reserved address across two checks more than six seconds apart. Strict SSH succeeded. The selector had zero restarts. Court selection, DHCP and restoration units remained inactive. The 1.77 seconds from manager start to Wi-Fi activation measures the client connection. The exact selector decision time was not observed. Automatic hotspot fallback still needs a boot away from home.

Nine timed trials returned to home Wi-Fi. Both phones joined simultaneously during a temporary PMF-disabled test. The owner then saved the PMF change for padel-court. The eighth trial verified the saved setting with real iPhone scoring. See the [diagnostic notes](wifi-diagnosis.md).

The owner selected Greece, the existing home Wi-Fi as the only trusted profile, and a Mac with a microSD reader for recovery. A local monitor and keyboard are available. The Mac SSH alias uses a reserved home address. Key-only login passed with strict host verification. The running kernel received cfg80211.ieee80211_regdom=GR at boot. The global runtime domain was DE and phy0 reported 99 while associated on channel 2. The saved boot parameter also reads GR. The connected home access point advertised DE in the cached country information. Confirm the current lease and verify host identity before every trial. The approved channel 6 exception below leaves the router and radio settings unchanged. A country change requires its own permission.

## Phone browser trial

On 18 December the owner used the saved court profile with the unprivileged server bound to http://10.42.0.1:8080. The operator signed in on the iPhone, played two games, tried undo and signed out. The sequence differed from the scripted loopback test. The console photo confirmed revision 16 and 15–15 in the current game after 13 point requests and two undos. SSH and home Wi-Fi returned automatically. Port 8080 was closed and the trial database removed. No ongoing web service or display worker was started. Future live tests require separate approval.

## Combined phone and display trial

The ninth switch used the same saved profile and one shared match owner for the unprivileged browser and calibrated display feed. The owner confirmed live LED scores, correct colors and service indicator, slight flicker on score changes and blanking at shutdown. The Pi restored home Wi-Fi at 18:44:47 EET and the worker requested clear six seconds later. The panel unit exited successfully and was collected. The trial did not enable automatic boot, a persistent web server or a permanent GPIO worker.

## Behavior

NetworkManager tries its existing home profile on boot. The separate selector starts a 30-second monotonic window at the first usable device observation. It accepts a single private IPv4 lease on the named home profile, without checking internet access. Otherwise it requests the preconfigured court profile. Unavailable device or manager queries retry with up to eight seconds of backoff. The choice in /run/padel-network/mode survives helper restarts and clears on reboot. Reconnects request the same mode. Verify the OS itself never roams to an unintended profile on radio loss.

The application runs as an ordinary user with `--wifi`. It reads only /run/padel-network/listen, which contains a monotonic timestamp and an IPv4 address. A missing, invalid or five-second-old file closes the HTTP listener. The owner and display continue operating. Changing addresses replaces sockets. A phone may need to sign in again on a different IP. HTTP traffic is visible to on-path observers. Use only a trusted local link and a separate operator passphrase.

## Enabling automatic selection

The timed phone tests forced court mode. They did not exercise the initial 30-second choice. On the Mac, build the separate activation tool from the same revision as the installed files.

```sh
mkdir -p .local
.venv/bin/python deploy/boot.py > .local/auto-boot.py
shasum -a 256 .local/auto-boot.py
```

After transfer approval, stage only the resulting file in a new private directory and compare its SHA-256 on the Pi. Keep it for reversal. Run these commands from that directory at the supervised Pi console with separate approval for privileged checks and boot changes.

```sh
sudo /usr/bin/python3 -IB auto-boot.py check
sudo /usr/bin/python3 -IB auto-boot.py enable
systemctl show padel-network.service -p UnitFileState -p ActiveState
```

The enable command repeats preflight. It checks hashes for the helper, DHCP configuration and five units, verifies the boot mount and recovery marker, and checks for active services, overrides, conflicts, a changed home profile name or a blocked channel. It saves the original settings in `/etc/padel-network.conf.before-auto`, enables only the selector and releases the rehearsal guard. Expect enabled and inactive. No reboot or connection change occurs. A failed check means stop and investigate. Do not rerun provisioning.

On a separately approved supervised boot, keep the console available. Check the choice, service startup and SSH at home. Away, verify the beacon and a phone lease. The network service alone provides neither a web server nor an LED worker. The trial timer stays inactive so court mode persists.

```sh
systemctl status --no-pager padel-network.service padel-dhcp.service padel-restore.timer
cat /run/padel-network/mode
journalctl -b -o short-monotonic --no-pager -u padel-network.service -u padel-dhcp.service
```

For approved reversal while in home range, stop any trial timer and request home recovery from the local console before disabling. Verify that home SSH works and the selector and DHCP are inactive. If activation has only been scheduled and all units remain inactive on home Wi-Fi, just run the disable command.

```sh
sudo systemctl stop padel-restore.timer
sudo systemctl start padel-restore.service
sudo /usr/bin/python3 -IB auto-boot.py disable
systemctl show padel-network.service -p UnitFileState -p ActiveState
```

Expect disabled and inactive. The tool restores the rehearsal guard and refuses to overwrite later configuration edits. Preserve the backup. If home is unavailable, the restore service may retry until the profile is reachable.

## Staged configuration

The owner installed the revised radio check on 18 December. The previous helper is preserved at `/usr/local/lib/padel/network.py.before-radio-01`. The rehearsal guard was released during boot enablement. The original staging bundle predates the radio update.

The installer refuses existing destinations. Do not rerun it. The owner installed the network helper, DHCP configuration, five units, root-only settings and a separate NetworkManager keyfile. The new profile uses 2.4 GHz channel 6, WPA2-Personal and a password generated locally on the Pi. No need to disclose it in chat. The saved home network and SSH keys are unchanged.

The rehearsal setting defaults to enabled. While enabled, the helper refuses both selector and court commands. The restore action stops the dedicated DHCP unit and records home mode. If it cannot confirm home connectivity it fails without requesting any connection. The restore service has restart-on-failure. Stop it from the console if repeated failures occur. A separate approval and a working console are required to release the rehearsal guard and try an actual network change. Do not run the live trial commands below with the guard in place.

### Court compatibility setting

The repository version of `deploy/stage.py` builds an installer on the Mac. The installer requires `PADEL_EXPECTED_HOME` in its environment, set to the previously verified home IPv4 address and prefix (for example `192.168.1.7/24`). It checks that address before creating files and again before the timer rehearsal. The reference Pi used a fixed local address check. The configurable version has been tested with synthetic data only. Keep the actual value outside source control.

For new staging, deploy/stage.py sets PMF to disabled only on the WPA2 court profile. Keep the old installer as historical evidence. Do not rerun it to update existing installations. The new setting retains encryption but reduces protection against forged disconnects. To reverse only this setting under separate approval, first confirm home connectivity and an inactive court profile. Then run `sudo nmcli connection modify id padel-court wifi-sec.pmf default` on the Pi. This restores the original default policy without activating the profile.

### Reversal inventory

Under separate removal approval, confirm the home lease and inactive court profile first. Stop the new timer and services and disable only padel-network.service if later enabled. Remove the inactive padel-court profile using NetworkManager. Confirm the associated keyfile at /etc/NetworkManager/system-connections/padel-court.nmconnection is gone. Remove only the new /etc/padel-network.conf, /etc/padel-dhcp.conf, /usr/local/lib/padel/network.py and the five files padel-{network,court,dhcp,restore}.service and padel-restore.timer in /etc/systemd/system. Reload systemd and verify home SSH. The temporary mode file under /run/padel-network clears at boot. Preserve application releases, interpreters, existing Wi-Fi profiles and boot files.

## Staging checklist

1. Confirm a maintenance window, physical operator, safe shutdown access, home DHCP lookup and verified SSH host identity. Check the actual boot mount, radio state, profile names and types, private subnet, port conflicts, forwarding and installed tools. Preserve the existing profile, SSH keys, environments and releases. Prepare protected recovery media and backups locally.
2. With separate provisioning approval, preview an allowlisted transfer. The intended root-owned files are deploy/network.py at /usr/local/lib/padel/network.py, deploy/padel-dhcp.conf at /etc/padel-dhcp.conf and the deploy units under /etc/systemd/system. Keep every unit disabled. Validate with `systemd-analyze verify` and `dnsmasq --test --conf-file=/etc/padel-dhcp.conf`. Validate the device output parser against the installed nmcli. Set PADEL_HOME in a root-only /etc/padel-network.conf to the unique existing profile name. Set PADEL_CHANNEL to the agreed channel (1, 6 or 11) and match it exactly in the inactive profile. Never place passwords there.
3. Stage an **inactive** NetworkManager profile named padel-court for wlan0, SSID PADEL-SCORE, AP mode, 2.4 GHz, WPA2-Personal with a strong locally provisioned secret, autoconnect off, manual 10.42.0.1/24, never-default, IPv6 disabled. Exclude overlapping subnets and competing DHCP servers. Confirm IPv4 and IPv6 forwarding are off. No shared mode, upstream DNS or captive portal. Inspect effective network exposure on both modes.
4. After final provisioning generate two labels locally outside the repository. Print “1 Join Wi-Fi” with the SSID and Wi-Fi QR and “2 Open scoreboard” with http://10.42.0.1:8080 and the URL QR. Anyone scanning the first can obtain the network password. Keep operator credentials out of both.

## Radio preflight

Before installation the owner approved a temporary syntax check. The seven files matched the Mac hashes, systemd and dnsmasq accepted the syntax, and the temporary directory was removed. The read-only check below uses channel 6 as a candidate. It does not configure the channel or activate Wi-Fi.

```sh
PADEL_CHANNEL=6 "$HOME/ledmatrix/.venv/bin/python" -I -B network.py check
```

Run from a separately approved staging directory before starting any switch unit. A nonzero exit means stop. The original helper stopped on DE/99. The revised helper accepts the observed DE (DFS-ETSI) and phy0 99 pair on channel 6 only when the running kernel received a single GR boot parameter. It retains the existing GR path. A driver code of 99 supplies no independent confirmation of Greece. Both paths require forwarding off and exactly one unrestricted matching frequency row reporting at most 20 dBm. The read-only Pi preflight passed at 2437 MHz, 20.0 dBm. This is a reported channel limit. It does not measure radiated power, change radio settings, inspect the saved channel or prove AP operation. See the [Greek regulator’s Wi-Fi guidance](https://www.eett.gr/docs/sychnes-erotiseis-gia-parochoys/fasma-radiosychnotiton/wifi/). A blocked automatic fallback leaves the selector free to accept a later home connection.

## Recovery rehearsal and trials

The first supervised trial completed on 18 December. The timer started at 17:29:50 EET, DHCP started at 17:29:55 and home recovery finished at 17:32:55. No DHCP acknowledgement was recorded. Later trials verified phone access. Keep device-specific trial launchers private. Do not start a switch from home Wi-Fi SSH without a verified recovery route. Confirm a working local terminal or complete the plan’s spare-system recovery test first.

These are proposed Pi commands for separately approved supervised trials. Keep the selector disabled at boot. First test on a spare setup or with local console supervision. A card reader alone does not demonstrate a working recovery path.

- With the Pi safely shut down and both supplies disconnected, insert the card into the Mac. Create an empty PADEL.OFF file at the root of the FAT boot volume, eject safely and reinstall. Confirm /boot/firmware is that mounted volume. The selector and court helpers should be skipped and the unchanged home profile should reconnect. Verify home SSH. Remove the marker only during another safe shutdown after the rehearsal. If the Pi is unreachable without a safe way to shut down, use supervised console recovery before attempting any switch.
- On home Wi-Fi rehearse `sudo systemctl start padel-restore.timer` and inspect `systemctl list-timers padel-restore.timer`. Wait for expiry independently of SSH. Confirm the restore service stopped the selector and DHCP, recorded home mode and left the already active home connection intact. Verify real restoration from AP on a spare setup or under console supervision before a remote switch.
- For an approved trial in home range, start the timer again and confirm a future deadline. Only then run `sudo systemctl start padel-court.service && sudo systemctl start padel-network.service`. The latter may disconnect SSH. Let the first timer expire after 180 seconds. Check `ssh -o BatchMode=yes -o StrictHostKeyChecking=yes ledmatrix` from home and verify the current DHCP address. Restore stops the selector, so restart it with `sudo systemctl start padel-network.service` after confirming home mode to test the browser on port 8080. Confirm prior state. SSH loss alone is inconclusive.
- Repeat with a fresh timer. Join PADEL-SCORE, choose to stay connected without internet, open http://10.42.0.1:8080 and verify SSH host identity before connecting at the court IP. Cancel with `sudo systemctl stop padel-restore.timer` only after successful recovery proof and verified AP access. For manual return, run `sudo systemctl start padel-restore.service`, reconnect at home and restart the selector as above. Make deliberate switches between points only. Never expose these commands via HTTP.
- For rollback leave the selector disabled, stop the timer and invoke restore. Verify the home lease, SSH, DHCP shutdown and inactive court profile. Remove only newly staged files and profile under separate change approval. Preserve backups and earlier releases.

## Print the court labels

The Mac generates an A4 sheet with a large pair (70 × 85 mm per label) and a compact pair (50 × 65 mm). Choose one pair for the enclosure. The first code contains the Wi-Fi password. Keep the PDF, spare labels and print queue private. The second contains only the local scoreboard URL. Neither contains the operator login.

On a new Mac, create a separate environment for printing. These packages stay off the Pi.

```sh
.venv/bin/python -m venv .local/labelenv
.local/labelenv/bin/python -m pip install --only-binary=:all: reportlab==5.1.3 zxing-cpp==3.2.2 pypdfium2==5.15.2
```

From the project directory, run the following in a private Terminal. Enter the current hotspot password twice at the hidden prompts. The tool renders the PDF in memory and checks both codes at 150 and 300 dpi before replacing the private file. The check confirms the encoded text matches the input. Joining with the phone confirms the password works.

```sh
.local/labelenv/bin/python deploy/labels.py && open .local/labels/court-labels.pdf
```

Print at actual size. Measure the 50 mm line before cutting. Scan **1 Join Wi-Fi**, accept the no-internet connection and scan **2 Open scoreboard** when the web app is running. The app must be started separately until automatic application startup is installed. If the camera offers a saved connection, record that fact. A remembered password can mask an incorrect printed password. Retest both codes on the finished enclosure.

## Single-phone resilience test

The first fallback rehearsal on 18 December used a temporary missing trusted profile name for the selector alone. The Pi remained in home range. The installed selector started the real hotspot and DHCP became active 34.50 seconds after selector launch. The operator was interrupted before joining. The timer restored home, the original selector restarted and no temporary override remained. This measures service activation in a running system. Off-site startup, phone lease time and authenticated page time require separate observations.

On the repeat, DHCP became active after 33.67 seconds. The owner confirmed that both printed scans worked and the same tab recovered the score after Wi-Fi returned. The logs recorded one station connection, one disconnection and one DHCP acknowledgement. Count this as operator-observed browser recovery. A separate radio reassociation was not established. The timer restored home, the normal selector resumed, both trial ports closed and no temporary match or override remained.

Sign in and start a disposable match. Score Blue once (15–0). Switch phone Wi-Fi off for ten seconds and return to the open tab. Expect **Disconnected** and disabled controls. Rejoin PADEL-SCORE, return to that tab and confirm 15–0 without starting another match. Score Orange once (15–15) and undo (15–0). Record any sign-in, reload, duplicate point or manual recovery needed. Repeat with the remotes later so the match can advance while the phone is away.

## Cold-boot measurements

Use the local console with the owner present and the approved test setup. Leave saved networks unchanged. A timer that forces a home return would interrupt an off-site match. Verify it is inactive. With a separate stopwatch, record power-on, first visible beacon, phone address acquisition and first authenticated page. Identify the assigned IP in phone Wi-Fi settings. Use the monotonic timestamps below to separate OS startup from network startup. Record the 30-second budget from the first usable device observation separately from the service start time. If the observation time is unavailable, report only measured intervals.

```sh
systemctl show NetworkManager.service padel-network.service padel-dhcp.service -p Id -p ActiveEnterTimestampMonotonic -p ActiveState -p NRestarts
systemctl is-active padel-restore.timer
cat /run/padel-network/mode
ip -4 route show default
cat /proc/sys/net/ipv4/ip_forward /proc/sys/net/ipv6/conf/all/forwarding
```

Away, expect court mode, active DHCP, no default route and both forwarding flags zero. At home without upstream internet, expect home mode and inactive court DHCP. Restore internet without changing the Wi-Fi profile and verify the mode stays fixed. If the trusted network reappears during court play, verify the hotspot stays up. On a subsequent home boot, verify home SSH and the same match if using persistent storage. Keep trial credentials, device IDs and raw logs private.

## Exit checks

After independent approval for boot selection, measure cold boots at home without internet, away and back home. Record power-on, manager-ready, deadline, beacon, phone lease and first authenticated page. Target 45 seconds from manager readiness away, reporting OS startup separately. Use one operator phone to scan both printed codes, sign in and score. Disconnect it from Wi-Fi, rejoin and verify the same match, current score and undo history. Verify rejected unauthorized writes, failed DHCP, address changes, home loss and delayed home return. Check state and undo across restart. Confirm no WAN route or unintended listener. Repeat with both remotes in Phase 5.

References for staging include the [nmcli manual](https://networkmanager.pages.freedesktop.org/NetworkManager/NetworkManager/nmcli.html) and [dnsmasq options](https://thekelleys.org.uk/dnsmasq/docs/dnsmasq-man.html).

## Home recovery rehearsal

On 18 December the installed timer started at 16:52:36 EET with the selector disabled. The restore service ran at 16:55:37 and finished successfully at 16:55:38. It recorded home mode and confirmed the existing home connection without requesting a switch. SSH reconnected at the reserved address. The court profile remained inactive and no DHCP listener was found. All five units ended inactive. The later console trial verified a live return.

## Timer test result

On 18 December the Pi required interactive administrator authentication for the system timer. A separate unprivileged user timer stopped 11 seconds into the 180-second delay after logout. Both temporary units were confirmed unloaded. Never rely on this user timer for recovery.

The owner ran the system-level rehearsal from Mac Terminal. The system timer started at 16:46:00 EET and executed the harmless command at 16:49:00 with SSH disconnected. Both units deactivated successfully and unloaded. This establishes timer independence only. The following procedure is for any separately approved repeat. Authenticate only at the local interactive prompt. This schedules a harmless command and exits SSH. The timer is collected automatically. To cancel early on the Pi, use `sudo systemctl stop padel-system-proof.timer`.

```sh
ssh -t -o BatchMode=yes -o StrictHostKeyChecking=yes ledmatrix 'sudo systemd-run --unit=padel-system-proof --collect --on-active=180s --timer-property=AccuracySec=1s /usr/bin/true'
```

After at least 185 seconds, check for successful service execution in the system journal. A timer start on its own is insufficient. The subsequent console trial verified the return from court mode.

```sh
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes ledmatrix 'journalctl --no-pager -u padel-system-proof.timer -u padel-system-proof.service --since "10 minutes ago"'
```
