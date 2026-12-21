#!/home/argyris/ledmatrix/app-20261213-01/venv/bin/python -B
"""Supervised PIN, native display and shutdown check on home Wi-Fi."""
import hashlib
import os
from pathlib import Path
import runpy
import signal
import socket
import subprocess
import sys
from threading import Event

ROOT = Path("/home/argyris/pin1")
HOST = "192.168.68.60"
CONSOLE = "2397ba4ee696130f0c6db2df18f58869bea19777e7483c5fe82c5ec9911f2e2c"
WORKER = "8ff269063835b5c348944fcf7519e0569df7c2a6b989695270378928950be2d0"

# Runs with isolated system Python. The web child drops privileges at exec.
SUPERVISOR = """
import hashlib, os, pwd, select, socket, subprocess, tempfile
from pathlib import Path
user = pwd.getpwnam("argyris")
if not user.pw_uid or int(os.environ["SUDO_UID"]) != user.pw_uid:
    raise SystemExit("Wrong console account")
root = Path("/home/argyris/pin1")
path = root / ("panel-%d.sock" % os.getpid())
helper, app = socket.socketpair()
with helper, app:
    proc = subprocess.Popen([
        "/home/argyris/ledmatrix/app-20261213-01/venv/bin/python",
        "-B", str(root / "matrix"), "--serve", str(app.fileno()), str(path)],
        cwd=root, pass_fds=(app.fileno(),), user=user.pw_uid, group=user.pw_gid,
        extra_groups=[], env={"HOME":user.pw_dir,"PATH":"/usr/bin:/bin","LANG":"C.UTF-8"})
    app.close()
    try:
        helper.settimeout(12)
        if helper.recv(1) != b"S":
            raise SystemExit("Display socket unavailable")
        with tempfile.TemporaryDirectory(dir="/usr/local/lib", prefix="padel-live.") as folder:
            exe = Path(folder) / "padel-native"
            binary = Path("/home/argyris/live40/padel-native").read_bytes()
            if hashlib.sha256(binary).hexdigest() != WORKER:
                raise SystemExit("Worker changed")
            exe.write_bytes(binary)
            exe.chmod(0o700)
            subprocess.run(["/usr/bin/systemd-run","--collect","--unit=padel-phone-panel.service",
                "-p","LimitRTPRIO=99","-p","RuntimeMaxSec=220s","-p","TimeoutStopSec=3s",
                "-p","NoNewPrivileges=yes",str(exe),"argyris",str(path)],check=True,timeout=10)
            if helper.recv(1) != b"R":
                raise SystemExit("First frame not confirmed")
        helper.sendall(b"G")
        if select.select([helper], [], [], 180)[0]:
            if helper.recv(1, socket.MSG_PEEK):
                handle(helper)
                helper.close()
                proc.wait(timeout=20)
        else:
            print("Test ended without shutdown.")
    except (KeyboardInterrupt, subprocess.TimeoutExpired):
        pass
    finally:
        if proc.poll() is None:
            proc.terminate()
        proc.wait()
"""


def serve(fd, path, console):
    from scoreboard.feed import display_feed
    from scoreboard.listener import follow
    from scoreboard.owner import Owner
    from scoreboard.power import exchange
    from scoreboard.web import create_app
    stop = Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    with socket.socket(fileno=fd) as peer:
        peer.settimeout(4)
        owner = Owner(console["DB"])
        try:
            with display_feed(path, owner, native=True) as ready:
                peer.sendall(b"S")
                if not ready.wait(12):
                    raise SystemExit("No display acknowledgement")
                path.unlink(missing_ok=True)
                peer.sendall(b"R")
                if peer.recv(1) != b"G":
                    return
                app = create_app(owner, native=True, shutdown=lambda: exchange(peer))
                print(f"Matrix ready. Open http://{HOST}:8080 now. 180 seconds.", flush=True)
                follow(app, read=console["home"], stop=stop)
        finally:
            owner.db.close()


def main():
    if os.getuid() == 0 or os.geteuid() == 0:
        raise SystemExit("Start without sudo.")
    os.umask(0o077)
    if hashlib.sha256((ROOT / "run").read_bytes()).hexdigest() != CONSOLE:
        raise SystemExit("Console launcher changed")
    console = runpy.run_path(str(ROOT / "run"))
    if len(sys.argv) == 4 and sys.argv[1] == "--serve":
        return serve(int(sys.argv[2]), Path(sys.argv[3]), console)
    if (len(sys.argv) != 1 or not os.isatty(0) or not os.ttyname(0).startswith("/dev/tty")
            or os.getenv("SSH_CONNECTION") or console["home"]() != HOST):
        raise SystemExit("Use the local Pi keyboard on home Wi-Fi.")
    with socket.socket() as check:
        check.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            check.bind((HOST, 8080))
            check.listen()
        except OSError:
            raise SystemExit("Port busy. Stop the recovery app first.") from None
    def output(*args):
        return subprocess.check_output(args, text=True, timeout=5).strip()
    if (not console["DB"].is_file() or output("vcgencmd", "get_throttled") != "throttled=0x0"
            or "snd_bcm2835" in Path("/proc/modules").read_text()
            or output("systemctl", "show", "padel-phone-panel.service", "-p", "ActiveState",
                      "--value") != "inactive"
            or subprocess.run(["pgrep", "-x", "padel-native|text-example|demo"],
                              stdout=subprocess.DEVNULL).returncode != 1):
        raise SystemExit("Check match, power, audio or existing display worker.")
    source = (ROOT / "poweroff.py").read_bytes()
    if hashlib.sha256(source).hexdigest() != console["DIGEST"]:
        raise SystemExit("Helper verification failed.")
    program = "__name__ = 'helper'\n" + source.decode() + f"\nWORKER={WORKER!r}\n" + SUPERVISOR
    os.execv("/usr/bin/sudo", ["sudo", "-k", "/usr/bin/python3", "-IB", "-c", program])


if __name__ == "__main__":
    main()
