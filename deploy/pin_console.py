#!/home/argyris/ledmatrix/app-20261213-01/venv/bin/python -B
"""Manual home-only PIN trial. Run as the normal user on the Pi console."""
import hashlib
import os
from pathlib import Path
import socket
import subprocess
import sys

ROOT = Path("/home/argyris/pin1")
DB = ROOT / "match.sqlite"
HOST = "192.168.68.60"
DIGEST = "cf82f489754baff66d223c7c23aee8ee2c3fc22445461dff32d7edb37d025c7c"

# Executed by the isolated system interpreter. Only the child gets the app
# environment. No named socket, installed service, or permanent sudo grant.
SUPERVISOR = """
import os, pwd, select, socket, subprocess
account = pwd.getpwnam("argyris")
if account.pw_uid == 0 or int(os.environ["SUDO_UID"]) != account.pw_uid:
    raise SystemExit("Wrong console account")
helper, app = socket.socketpair()
with helper, app:
    proc = subprocess.Popen([
        "/home/argyris/ledmatrix/app-20261213-01/venv/bin/python",
        "-B", "/home/argyris/pin1/run", "--serve", str(app.fileno())],
        cwd="/home/argyris/pin1", pass_fds=(app.fileno(),),
        user=account.pw_uid, group=account.pw_gid, extra_groups=[],
        env={"HOME":account.pw_dir, "PATH":"/usr/bin:/bin", "LANG":"C.UTF-8"})
    app.close()
    try:
        if select.select([helper], [], [], 600)[0]:
            if helper.recv(1, socket.MSG_PEEK):
                handle(helper)
                helper.close()
                proc.wait(timeout=20)
        else:
            print("Ten-minute test window ended.")
    except (KeyboardInterrupt, subprocess.TimeoutExpired):
        pass
    finally:
        if proc.poll() is None:
            proc.terminate()
        proc.wait()
"""


def home():
    from scoreboard.listener import address
    if Path("/run/padel-network/mode").read_text().strip() == "home" and address() == HOST:
        return HOST
    return None


def serve(fd):
    from scoreboard.listener import follow
    from scoreboard.owner import Owner
    from scoreboard.power import exchange
    from scoreboard.web import create_app
    with socket.socket(fileno=fd) as peer:
        peer.settimeout(4)
        owner = Owner(DB)
        try:
            app = create_app(owner, shutdown=lambda: exchange(peer))
            print(f"Open http://{HOST}:8080 on home Wi-Fi. Ctrl+C cancels before confirmation.", flush=True)
            follow(app, read=home)
        finally:
            owner.db.close()


def main():
    if os.getuid() == 0 or os.geteuid() == 0:
        raise SystemExit("Start without sudo.")
    os.umask(0o077)
    if len(sys.argv) == 3 and sys.argv[1] == "--serve":
        return serve(int(sys.argv[2]))
    if (len(sys.argv) != 1 or not os.isatty(0) or not os.ttyname(0).startswith("/dev/tty")
            or os.getenv("SSH_CONNECTION") or not home()):
        raise SystemExit("Use the local Pi keyboard on home Wi-Fi.")
    with socket.socket() as check:
        check.bind((HOST, 8080))
    source = (ROOT / "poweroff.py").read_bytes()
    if hashlib.sha256(source).hexdigest() != DIGEST:
        raise SystemExit("Helper verification failed.")
    if not DB.exists():
        subprocess.run([sys.executable, "-B", "-m", "scoreboard.main", "--init",
                        "--db", str(DB)], cwd=ROOT, check=True)
    from scoreboard.owner import Owner
    owner = Owner(DB)
    owner.db.close()
    print("PIN database ready. Authorize the one-shot shutdown helper at the sudo prompt.", flush=True)
    program = "__name__ = 'helper'\n" + source.decode() + SUPERVISOR
    os.execv("/usr/bin/sudo", ["sudo", "-k", "/usr/bin/python3", "-IB", "-c", program])


if __name__ == "__main__":
    main()
