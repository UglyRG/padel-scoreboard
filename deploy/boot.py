"""Build on Mac. Release or reinstate the installed selector's rehearsal guard."""
import argparse
import hashlib
from ipaddress import IPv4Interface, IPv4Network
import os
from pathlib import Path
import subprocess
import tempfile

NETWORK = "padel-network.service"
UNITS = (NETWORK, "padel-restore.timer", "padel-restore.service",
         "padel-court.service", "padel-dhcp.service")
SYSTEM = Path("/etc/systemd/system")
BOOT = Path("/boot/firmware")
CONFIG = Path("/etc/padel-network.conf")
BACKUP = Path("/etc/padel-network.conf.before-auto")
HELPER = Path("/usr/local/lib/padel/network.py")
DHCP = Path("/etc/padel-dhcp.conf")
HASHES = None  # filled by build()


def build():
    source = Path(__file__)
    hashes = {name: hashlib.sha256((source.parent / name).read_bytes()).hexdigest()
              for name in (*UNITS, HELPER.name, DHCP.name)}
    return source.read_text().replace("HASHES = None  # filled by build()",
                                      "HASHES = " + repr(hashes), 1)


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def run(*args):
    return subprocess.run(args, check=True, timeout=30, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          env={"LC_ALL": "C", "PADEL_CHANNEL": "6",
                               "PATH": "/usr/sbin:/usr/bin:/sbin:/bin"}).stdout.strip()


def prop(unit, key):
    return run("systemctl", "show", unit, "-p", key, "--value")


def verify():
    require(BOOT.is_mount() and not (BOOT / "PADEL.OFF").exists(), "Check boot mount or marker")
    for path in (HELPER, DHCP, *(SYSTEM / u for u in UNITS)):
        require(hashlib.sha256(path.read_bytes()).hexdigest() == HASHES[path.name],
                f"Unexpected installed file: {path.name}")
    for unit in UNITS:
        require(prop(unit, "ActiveState") == "inactive" and not prop(unit, "DropInPaths")
                and prop(unit, "FragmentPath") == str(SYSTEM / unit), "Check unit " + unit)
        expected_state = "disabled" if unit == NETWORK else "static"
        require(prop(unit, "UnitFileState") == expected_state, "Check startup state of " + unit)
    run("dnsmasq", "--test", f"--conf-file={DHCP}")
    require(not run("ss", "-H", "-lun", "sport", "=", ":67"), "DHCP port busy")
    run("/usr/bin/python3", "-IB", str(HELPER), "check")
    name = run("nmcli", "-e", "no", "-g", "GENERAL.CONNECTION", "device", "show", "wlan0")
    lease = IPv4Interface(run("nmcli", "-g", "IP4.ADDRESS", "device", "show", "wlan0"))
    require(any(lease.ip in IPv4Network(net) for net in
                ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
            and (lease.network.prefixlen >= 31 or lease.ip not in
                 (lease.network.network_address, lease.network.broadcast_address)),
            "Check home lease")
    for route in run("ip", "-4", "route").splitlines():
        target = route.split()[0]
        require(target == "default" or not IPv4Network(target).overlaps(
            IPv4Network("10.42.0.0/24")), "Court subnet conflict")
    profiles = run("nmcli", "-e", "no", "-g", "NAME", "connection", "show").splitlines()
    require(name and name != "padel-court" and profiles.count(name) == 1
            and profiles.count("padel-court") == 1, "Check profile names")
    expected = f'PADEL_HOME="{name}"\nPADEL_CHANNEL=6\nPADEL_REHEARSAL=1\n'.encode()
    require(CONFIG.read_bytes() == expected, "Check home connection or rehearsal guard")
    return expected


def live(original):
    require(original.endswith(b"PADEL_REHEARSAL=1\n"), "Invalid backup")
    return original.removesuffix(b"1\n") + b"0\n"


def write_config(data):
    with tempfile.NamedTemporaryFile(dir=CONFIG.parent, delete=False) as tmp:
        tmp.write(data)
        tmp.flush()
        os.fsync(tmp.fileno())
    os.replace(tmp.name, CONFIG)


def disable():
    require(all(prop(unit, "ActiveState") == "inactive" for unit in UNITS),
            "Restore home and stop the trial timer before disabling")
    original = BACKUP.read_bytes()
    require(CONFIG.read_bytes() in (live(original), original), "Settings changed since backup")
    run("systemctl", "disable", NETWORK)
    require(prop(NETWORK, "UnitFileState") == "disabled", "Check selector enablement")
    write_config(original)
    print("Boot selection disabled. Guard restored. Current connection unchanged.")


def enable():
    original = verify()
    if not os.path.lexists(BACKUP):
        with BACKUP.open("xb") as file:
            file.write(original)
            file.flush()
            os.fsync(file.fileno())
    require(BACKUP.read_bytes() == original, "Existing backup differs")
    try:
        run("systemctl", "enable", NETWORK)
        require(prop(NETWORK, "UnitFileState") == "enabled"
                and prop(NETWORK, "ActiveState") == "inactive", "Check enablement")
        write_config(live(original))
        require(CONFIG.read_bytes() == live(original), "Check guard")
    except BaseException:
        disable()
        raise
    print("Automatic selection enabled for next boot. No service started.")


if __name__ == "__main__":
    if HASHES is None:
        print(build(), end="")
    else:
        parser = argparse.ArgumentParser()
        parser.add_argument("action", choices=["check", "enable", "disable"])
        args = parser.parse_args()
        require(os.geteuid() == 0, "Administrator privileges required")
        os.umask(0o077)
        if args.action == "check":
            verify()
            print("Selector preflight passed. No changes.")
        elif args.action == "enable":
            enable()
        else:
            disable()
