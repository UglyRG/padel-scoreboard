"""Socket-activated Pi helper. Install root-owned outside the app directory."""
import socket
import subprocess


def handle(client):
    client.settimeout(2)
    if client.recv(6, socket.MSG_WAITALL) != b"POWER\n":
        client.sendall(b"N")
        return
    try:
        # PID 1 owns the timer even if the app exits or Wi-Fi drops.
        result = subprocess.run([
            "/usr/bin/systemd-run", "--quiet", "--collect", "--unit=padel-poweroff-delay",
            "--on-active=6s", "--timer-property=AccuracySec=100ms",
            "/usr/bin/systemctl", "--no-block", "poweroff",
        ], timeout=3)
    except OSError:
        client.sendall(b"N")
        return
    except subprocess.TimeoutExpired:
        return
    # A name collision could indicate an existing timer.
    client.sendall(b"Y" if result.returncode == 0 else b"?")


if __name__ == "__main__":
    with socket.socket(fileno=0) as connection:
        handle(connection)
