"""Pi-only network selector. Install separately from the unprivileged application."""
import argparse
import logging
import os
import re
from ipaddress import IPv4Interface, IPv4Network
from pathlib import Path
import subprocess
import time

RUN = Path("/run/padel-network")
PRIVATE = tuple(map(IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))
AP = "padel-court"
COURT = IPv4Interface("10.42.0.1/24")
DHCP = "padel-dhcp.service"


def command(*args, timeout=3):
    return subprocess.run(args, check=True, text=True, timeout=timeout,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          env={"LC_ALL": "C", "PATH": "/usr/sbin:/usr/bin:/sbin:/bin"}).stdout


def observe():
    # One snapshot, no profile settings or credentials.
    data = command("/usr/bin/nmcli", "-e", "no", "-g",
                   "GENERAL.STATE,GENERAL.CONNECTION,IP4.ADDRESS", "device", "show", "wlan0")
    state, name, *addresses = data.splitlines()
    code = int(state.split()[0])
    if code <= 20:
        raise ValueError("Wi-Fi unavailable")
    if code != 100:
        return None, None
    values = [addr for line in addresses for addr in line.split(",") if addr]
    return name, IPv4Interface(values[0]) if len(values) == 1 else None


def publish(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(value)
    tmp.replace(path)


def check_radio():
    """Check the single onboard radio without scanning or changing its settings."""
    channel = os.environ.get("PADEL_CHANNEL")
    if channel not in {"1", "6", "11"}:
        raise ValueError("Set PADEL_CHANNEL to the agreed profile channel (1, 6 or 11)")
    reg = command("/usr/sbin/iw", "reg", "get")
    countries = re.findall(r"^\s*country ([A-Z0-9]{2}):", reg, re.M)
    # Home Wi-Fi advertises DE even on a GR boot. Limit this exception to
    # the observed single-radio layout and the provisioned court channel.
    greek = re.match(r"\s*global\s+country GR:", reg) and countries in (
        ["GR"], ["GR", "GR"], ["GR", "99"])
    if (channel == "6" and countries == ["DE", "99"]
            and re.match(r"\s*global\s+country DE: DFS-ETSI\s", reg)
            and re.search(r"^phy#0\s+country 99:", reg, re.M)):
        boot = [arg for arg in Path("/proc/cmdline").read_text().split()
                if arg.startswith("cfg80211.ieee80211_regdom=")]
        if boot != ["cfg80211.ieee80211_regdom=GR"]:
            raise ValueError("Court channel requires a Greek boot domain")
    elif not greek:
        raise ValueError("Check Wi-Fi domains before court use: " + "/".join(countries))
    # A custom driver domain (99) supplies no country confirmation. Check
    # the radio's own frequency restrictions even when the global code is GR.
    info = command("/usr/sbin/iw", "phy", "phy0", "info")
    mhz = 2407 + 5 * int(channel)
    rows = re.findall(rf"^[ \t]*\* {mhz}(?:\.0+)? MHz \[{channel}\] (.*)$", info, re.M)
    power = len(rows) == 1 and re.fullmatch(r"\((\d+(?:\.\d+)?) dBm\)", rows[0].strip())
    if not power:
        raise ValueError("Selected channel missing or restricted")
    if float(power[1]) > 20:
        raise ValueError("Reported channel limit exceeds 20 dBm")


def activate(profile):
    if profile == AP:
        check_radio()
    command("/usr/bin/nmcli", "-w", "10", "connection", "up", "id", profile,
            "ifname", "wlan0", timeout=12)


def dhcp(action):
    command("/usr/bin/systemctl", action, DHCP, timeout=8)


def check_forwarding():
    for setting in ("ipv4/ip_forward", "ipv6/conf/all/forwarding"):
        if (Path("/proc/sys/net") / setting).read_text().strip() != "0":
            raise ValueError("Forwarding enabled")


def restore(home, run=RUN, *, rehearsal=False):
    """Called after stopping the selector, including on the timed recovery path."""
    publish(run / "mode", "home")
    (run / "listen").unlink(missing_ok=True)
    try:
        dhcp("stop")
    finally:
        try:
            name, ip = observe()
        except (OSError, ValueError, subprocess.SubprocessError):
            name, ip = None, None
        if name != home or not usable(ip):
            if rehearsal:
                raise RuntimeError("Home could not be verified. No connection requested.")
            activate(home)
        elif rehearsal:
            print("Rehearsal verified active home Wi-Fi without switching", flush=True)


def usable(ip):
    return ip is not None and any(ip.ip in net for net in PRIVATE) and (
        ip.network.prefixlen >= 31 or ip.ip not in (ip.network.network_address,
                                                     ip.network.broadcast_address))


class Selector:
    def __init__(self, home, wait, run=RUN):
        self.home = home
        self.wait = wait
        self.run = run
        self.deadline = None
        mode = run / "mode"
        self.mode = mode.read_text() if mode.exists() else None
        if self.mode not in (None, "home", "court"):
            raise ValueError("Unknown network mode")
        self.dhcp = False
        self.retry = 0

    def withdraw(self):
        (self.run / "listen").unlink(missing_ok=True)
        if self.dhcp:
            dhcp("stop")
            self.dhcp = False

    def tick(self):
        try:
            self.select()
        except (OSError, ValueError, subprocess.SubprocessError):
            self.withdraw()
            raise

    def select(self):
        name, ip = observe()
        now = time.monotonic()
        if self.deadline is None:
            self.deadline = now + self.wait
        if self.mode is None:
            if name == self.home and usable(ip):
                choice = "home"
            elif name == AP or now >= self.deadline:
                check_forwarding()
                check_radio()
                choice = "court"
            else:
                return
            publish(self.run / "mode", choice)
            self.mode = choice
        court = self.mode == "court"
        target = AP if court else self.home
        if court:
            check_forwarding()
        if name != target or not usable(ip) or (court and ip != COURT):
            self.withdraw()
            if now >= self.retry:
                self.retry = now + 15
                activate(target)
            return
        if court and not self.dhcp:
            check_radio()
            self.dhcp = True
            dhcp("start")
        publish(self.run / "listen", f"{time.monotonic()} {ip.ip}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["watch", "restore", "court", "check"])
    parser.add_argument("--wait", type=int, default=30)
    args = parser.parse_args()
    if args.action == "check":
        try:
            check_forwarding()
            check_radio()
        except ValueError as exc:
            parser.exit(1, f"{exc}\n")
        print("Radio and forwarding preflight passed")
        return
    home = os.environ["PADEL_HOME"]
    if not home or home == AP or args.wait < 1:
        parser.error("Invalid home profile or timeout")
    rehearsal = os.environ.get("PADEL_REHEARSAL", "1") != "0"
    if rehearsal and args.action != "restore":
        parser.error("Court and selector disabled during home rehearsal")
    RUN.mkdir(mode=0o755, exist_ok=True)
    if args.action == "restore":
        restore(home, rehearsal=rehearsal)
        return
    if args.action == "court":
        check_forwarding()
        check_radio()
        publish(RUN / "mode", "court")
        return
    selector = Selector(home, args.wait)
    delay = 1
    while True:
        try:
            selector.tick()
            delay = 1
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            delay = min(delay * 2, 8)
            reason = str(exc) if isinstance(exc, ValueError) else "Network command failed"
            logging.warning("%s, retrying in %s seconds", reason, delay)
        time.sleep(delay)


if __name__ == "__main__":
    main()
