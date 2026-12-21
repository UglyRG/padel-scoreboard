"""One fixed request to a separately provisioned local service."""
import socket


def simulate():
    return "simulation"


def schedule():
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(4)
        client.connect("/run/padel-poweroff.sock")
        return exchange(client)


def exchange(client):
    try:
        client.sendall(b"POWER\n")
        reply = client.recv(1)
    except OSError:
        # The timer might already be armed. Never retry automatically.
        return "unknown"
    if reply == b"N":
        raise OSError("Shutdown unavailable")
    return "scheduled" if reply == b"Y" else "unknown"
