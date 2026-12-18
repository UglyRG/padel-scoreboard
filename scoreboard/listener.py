"""Follow a short-lived IPv4 lease published by the separate network helper."""
import logging
import time
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
from threading import Event

from waitress import create_server, wasyncore
from waitress.task import ThreadedTaskDispatcher

LEASE = Path("/run/padel-network/listen")
PRIVATE = tuple(map(IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


def address(path=LEASE):
    try:
        stamp, host = path.read_text().split()
        ip = IPv4Address(host)
        if 0 <= time.monotonic() - float(stamp) < 5 and any(ip in net for net in PRIVATE):
            return str(ip)
    except (OSError, ValueError):
        pass
    return None


def follow(app, read=address, stop=None, port=8080):
    """Use one dispatcher and Flask session key across socket replacements."""
    stop = stop or Event()
    pool = ThreadedTaskDispatcher()
    pool.set_thread_count(4)
    sockets = {}
    bound = None
    try:
        while not stop.is_set():
            host = read()
            if host != bound:
                wasyncore.close_all(sockets, ignore_all=True)
                bound = None
                app.config["TRUSTED_HOSTS"] = [host] if host else []
                app.config["NETWORK_HOST"] = f"{host}:{port}" if host else None
                if host:
                    try:
                        create_server(app, host=host, port=port, map=sockets,
                                      _dispatcher=pool, max_request_body_size=4096)
                        bound = host
                    except OSError:
                        wasyncore.close_all(sockets, ignore_all=True)
                        logging.warning("Wi-Fi listener unavailable, retrying")
            if bound:
                wasyncore.loop(timeout=0.25, count=1, map=sockets)
            else:
                stop.wait(1)
    except KeyboardInterrupt:
        pass
    finally:
        pool.shutdown()
        wasyncore.close_all(sockets, ignore_all=True)
