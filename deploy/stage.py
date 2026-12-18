"""Build on Mac. The resulting single-file installer runs only on the Pi."""
from ipaddress import IPv4Interface, IPv4Network
import os
from pathlib import Path
import re
import secrets
import subprocess
import uuid

UNITS = ("padel-network.service", "padel-dhcp.service", "padel-court.service",
         "padel-restore.service", "padel-restore.timer")
FILES = ("network.py", "padel-dhcp.conf", *UNITS)
PROFILE = Path("/etc/NetworkManager/system-connections/padel-court.nmconnection")
LIB = Path("/usr/local/lib/padel")
SYSTEM = Path("/etc/systemd/system")
CONFIG = Path("/etc/padel-network.conf")
DHCP = Path("/etc/padel-dhcp.conf")
PAYLOAD = None  # replaced by build()


def build():
    source = Path(__file__)
    contents = {name: (source.parent / name).read_bytes() for name in FILES}
    return source.read_text().replace("PAYLOAD = None  # replaced by build()",
                                      "PAYLOAD = " + repr(contents), 1)


def profile():
    return f"""[connection]
id=padel-court
type=wifi
uuid={uuid.uuid4()}
interface-name=wlan0
autoconnect=false

[wifi]
ssid=PADEL-SCORE
mode=ap
band=bg
channel=6

[wifi-security]
key-mgmt=wpa-psk
proto=rsn;
pairwise=ccmp;
group=ccmp;
pmf=1
psk={secrets.token_hex(16)}

[ipv4]
method=manual
address1=10.42.0.1/24
never-default=true

[ipv6]
method=disabled
""".encode()


def run(*args):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True, timeout=30,
                          env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
                          ).stdout.strip()


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def home(expected):
    fields = run("nmcli", "-e", "no", "-g", "GENERAL.STATE,GENERAL.CONNECTION,IP4.ADDRESS",
                 "device", "show", "wlan0").splitlines()
    require(len(fields) == 3 and fields[0].startswith("100 ") and
            fields[2] == expected, "Home address changed")
    name = fields[1]
    require(re.fullmatch(r"[a-zA-Z0-9._: +@()-]+", name) and name == name.strip(),
            "Home name needs safe manual configuration")
    return name


def install():
    require(os.geteuid() == 0, "Administrator privileges required")
    require(set(PAYLOAD) == set(FILES), "Incomplete payload")
    os.umask(0o077)
    expected = os.environ.get("PADEL_EXPECTED_HOME", "")
    require("/" in expected, "Set PADEL_EXPECTED_HOME to the trusted home IPv4 address/prefix")
    expected = str(IPv4Interface(expected))
    trusted = home(expected)
    names = run("nmcli", "-e", "no", "-g", "NAME", "connection", "show").splitlines()
    require(names.count(trusted) == 1 and "padel-court" not in names, "Profile conflict")
    for item in ("ipv4/ip_forward", "ipv6/conf/all/forwarding"):
        require((Path("/proc/sys/net") / item).read_text().strip() == "0", "Forwarding on")
    for route in run("ip", "-4", "route").splitlines():
        target = route.split()[0]
        if target != "default":
            require(not IPv4Network(target).overlaps(IPv4Network("10.42.0.0/24")),
                    "Court subnet conflict")
    require(not run("ss", "-H", "-lun", "sport", "=", ":67"), "DHCP port in use")
    require(not Path("/boot/firmware/PADEL.OFF").exists(), "Recovery marker present")
    for unit in UNITS:
        require(run("systemctl", "show", "-p", "LoadState", "--value", unit)
                == "not-found", "Existing unit detected")
    files = {LIB / "network.py": PAYLOAD["network.py"], DHCP: PAYLOAD[DHCP.name],
             CONFIG: f'PADEL_HOME="{trusted}"\nPADEL_CHANNEL=6\nPADEL_REHEARSAL=1\n'.encode()}
    files.update({SYSTEM / name: PAYLOAD[name] for name in UNITS})
    for path in (LIB, *files, PROFILE, Path("/run/padel-network")):
        require(not os.path.lexists(path), "Destination already exists")
    # Exclusive creation only. No replacement of any existing file or profile.
    LIB.mkdir(mode=0o700)
    for path, data in files.items():
        with path.open("xb") as out:
            out.write(data)
        if path != CONFIG:
            path.chmod(0o644)
    run("dnsmasq", "--test", f"--conf-file={DHCP}")
    run("systemd-analyze", "verify", "--man=no", *(str(SYSTEM / u) for u in UNITS))
    run("systemctl", "daemon-reload")
    for unit in UNITS:
        require(run("systemctl", "show", "-p", "UnitFileState", "--value", unit)
                in ("static", "disabled"), "Unexpected startup configuration")
    with PROFILE.open("xb") as out:
        out.write(profile())
    run("nmcli", "connection", "load", str(PROFILE))
    require("padel-court" in run("nmcli", "-g", "NAME", "con", "show").splitlines()
            and "padel-court" not in run("nmcli", "-g", "NAME", "con", "show",
                                         "--active").splitlines(), "Check profile state")
    require(home(expected) == trusted, "Home changed during staging")
    run("systemctl", "start", "padel-restore.timer")
    print("Inactive profile loaded. Home rehearsal armed for 180 seconds.")


if __name__ == "__main__":
    if PAYLOAD is None:
        print(build(), end="")
    else:
        try:
            install()
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            raise SystemExit(f"Staging stopped ({type(error).__name__}). Check partial files.") from None
