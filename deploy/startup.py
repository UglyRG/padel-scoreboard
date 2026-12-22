"""Build on Mac. Stage, verify and install disabled Pi services."""
import argparse
import grp
import hashlib
import os
from pathlib import Path
import pwd
import stat
import subprocess
import tempfile

HOME = Path("/home/argyris")
UNITS = Path("/etc/systemd/system")
LIB = Path("/usr/local/libexec")
GROUP = "padel-power"
APP = "padel-scoreboard.service"
PANEL = "padel-display.service"
POWER = "padel-poweroff.socket"
NAMES = (APP, PANEL, POWER, "padel-poweroff@.service")
HERE = Path(__file__).resolve().parent
SOURCES = {**{UNITS/name: HERE/name for name in NAMES},
           LIB/"padel-native": HOME/"live40/padel-native",
           LIB/"padel-poweroff.py": HOME/"board1/poweroff.py"}
HASHES = None  # built locally


def build():
    hashes = {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in NAMES}
    hashes.update({"padel-native": "8ff269063835b5c348944fcf7519e0569df7c2a6b989695270378928950be2d0",
                   "padel-poweroff.py": "cf82f489754baff66d223c7c23aee8ee2c3fc22445461dff32d7edb37d025c7c"})
    return Path(__file__).read_text().replace("HASHES = None  # built locally",
                                              "HASHES = " + repr(hashes), 1)


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def run(*args):
    return subprocess.check_output(args, timeout=40, text=True,
        env={"PATH":"/usr/sbin:/usr/bin:/sbin:/bin","LC_ALL":"C"}).strip()


def validate_units(paths):
    result = subprocess.run(["systemd-analyze", "verify", *paths], timeout=40,
                            text=True, stderr=subprocess.PIPE,
                            env={"PATH":"/usr/sbin:/usr/bin:/sbin:/bin","LC_ALL":"C"})
    require(result.returncode == 0 and not result.stderr.strip(),
            result.stderr.strip() or "Unit validation failed")


def prop(name, key):
    return run("systemctl", "show", name, "-p", key, "--value")


def contents(path, source):
    require(stat.S_ISREG(source.lstat().st_mode), "Expected regular file " + source.name)
    data = source.read_bytes()
    require(hashlib.sha256(data).hexdigest() == HASHES[path.name],
            "Unexpected file " + source.name)
    return data


def group():
    try:
        return grp.getgrnam(GROUP)
    except KeyError:
        return None


def idle():
    require(not run("ss","-H","-ltn","sport","=",":8080"), "Web port busy")
    require(prop("padel-phone-panel.service","ActiveState") == "inactive",
            "Manual panel still running")
    for name in (APP, PANEL, POWER):
        require(prop(name, "ActiveState") == "inactive", "Check " + name)
    require(not os.path.lexists("/run/padel-poweroff.sock"), "Power socket busy")


def verify_files():
    for path in SOURCES:
        contents(path,path)
        meta = path.stat()
        require(meta.st_uid == 0 and not meta.st_mode & 0o022, "Check ownership " + path.name)
    g = group()
    require(g is not None and not g.gr_mem and not any(p.pw_gid == g.gr_gid for p in pwd.getpwall()),
            "Check power group")
    for name in (APP,PANEL,POWER):
        require(prop(name,"FragmentPath") == str(UNITS/name) and not prop(name,"DropInPaths"),
                "Check service overrides for " + name)


def check():
    require(group() is None, "Group exists")
    for path, source in SOURCES.items():
        require(not os.path.lexists(path), "Already installed " + path.name)
        contents(path,source)
    for name in (APP,PANEL,POWER):
        require(not prop(name,"FragmentPath") and not prop(name,"DropInPaths"), "Existing " + name)
    idle()


def validate_stage():
    check()
    # The executable is only installed later. Validate against the same binary.
    with tempfile.TemporaryDirectory(dir=HERE) as folder:
        paths = []
        for name in NAMES:
            path = Path(folder)/name
            text = (HERE/name).read_text()
            for dest, src in SOURCES.items():
                if dest.parent == LIB:
                    text = text.replace(str(dest), str(src))
            path.write_text(text)
            paths.append(path)
        validate_units(paths)
    print("Staged units and sources verified. No installation.")


def install():
    check()
    for folder in (UNITS,LIB):
        meta = folder.lstat()
        require(stat.S_ISDIR(meta.st_mode) and meta.st_uid == 0 and not meta.st_mode & 0o022,
                "Unsafe destination")
    files = {path:contents(path,src) for path,src in SOURCES.items()}
    created = []
    run("groupadd","--system",GROUP)
    try:
        for path,data in files.items():
            with path.open("xb") as file:
                created.append(path)
                file.write(data)
                os.fchmod(file.fileno(),0o700 if path.name=="padel-native" else 0o644)
        validate_units([UNITS/n for n in NAMES])
        run("systemctl","daemon-reload")
        verify_files()
        require(prop(APP,"UnitFileState")=="disabled","Expected disabled app")
    except BaseException:
        for path in reversed(created):
            path.unlink()
        run("systemctl","daemon-reload")
        run("groupdel",GROUP)
        raise
    print("Installed and verified. Startup is disabled.")


def manual():
    verify_files()
    idle()
    require(prop(APP,"UnitFileState")=="disabled", "Expected disabled app")
    require(Path("/run/padel-network/mode").read_text().strip()=="home", "Check home mode")
    require(run("vcgencmd","get_throttled")=="throttled=0x0" and
            "snd_bcm2835" not in Path("/proc/modules").read_text(),"Check power or audio")
    require(not Path("/boot/firmware/PADEL.OFF").exists(),"Recovery marker present")
    try:
        run("systemctl","start",APP)
        for name in (APP,PANEL,POWER):
            require(prop(name,"ActiveState")=="active","Check " + name)
        input("Running. Press Enter here to stop the scoreboard. ")
    finally:
        run("systemctl","stop",APP,PANEL,POWER)
    idle()
    print("Stopped. Startup remains disabled.")


def remove():
    verify_files()
    idle()
    require(prop(APP,"UnitFileState")=="disabled","Disable startup first")
    for path in SOURCES:
        path.unlink()
    run("systemctl","daemon-reload")
    run("groupdel",GROUP)
    print("Removed startup files and power group. Match and releases untouched.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["check","install","test","remove"])
    action = parser.parse_args().action
    require(HASHES, "Use the built setup tool")
    if action=="check":
        validate_stage()
    else:
        require(os.geteuid()==0 and os.isatty(0) and not os.getenv("SSH_CONNECTION"),
                "Run with sudo on the Pi keyboard")
        {"install":install,"test":manual,"remove":remove}[action]()
