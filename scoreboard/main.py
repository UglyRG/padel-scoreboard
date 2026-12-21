import argparse
import re
from getpass import getpass
from pathlib import Path

from waitress import serve
from werkzeug.security import generate_password_hash

from .feed import NATIVE_LIMIT, display_feed
from .clickers import clicker_input
from .owner import Owner, initialize
from . import power
from .web import create_app


def hash_pin(pin):
    if not re.fullmatch(r"[0-9]{4}", pin):
        raise ValueError("Enter exactly four digits (0–9).")
    return "pin:" + generate_password_hash(pin)


def main():
    parser = argparse.ArgumentParser()
    setup = parser.add_mutually_exclusive_group()
    setup.add_argument("--init", action="store_true")
    setup.add_argument("--set-pin", action="store_true",
                       help="Set the operator PIN with the server stopped")
    parser.add_argument("--db", type=Path, default=Path(".local/score.sqlite"))
    parser.add_argument("--display-socket", type=Path)
    parser.add_argument("--clickers", type=Path, help="Private Blue/Orange Bluetooth mapping")
    parser.add_argument("--wifi", action="store_true", help="Follow the Pi network helper")
    shutdown = parser.add_mutually_exclusive_group()
    shutdown.add_argument("--simulate-shutdown", dest="shutdown", action="store_const",
                          const=power.simulate, help="Preview shutdown until app restart")
    shutdown.add_argument("--allow-shutdown", dest="shutdown", action="store_const",
                          const=power.schedule, help="Use the Pi poweroff service")
    parser.add_argument("--native-panel", action="store_true",
                        help="Use the 40 percent native worker profile")
    args = parser.parse_args()
    if args.native_panel and not (args.init or args.display_socket):
        parser.error("--native-panel requires --init or --display-socket")
    if args.init or args.set_pin:
        pin = getpass("Choose a four-digit scoreboard PIN: ")
        try:
            credential = hash_pin(pin)
        except ValueError as exc:
            parser.error(str(exc))
        if getpass("Repeat PIN: ") != pin:
            parser.error("PINs do not match")
    if args.init:
        args.db.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        initialize(args.db, credential,
                   brightness=NATIVE_LIMIT if args.native_panel else 30)
        return
    owner = Owner(args.db)
    try:
        if args.set_pin:
            owner.set_credential(credential)
            print("Operator PIN updated. Start the server to use it.")
            return
        with (display_feed(args.display_socket, owner, native=args.native_panel),
              clicker_input(owner, args.clickers) as clickers):
            app = create_app(owner, panel_mode=args.display_socket is not None,
                             native=args.native_panel, shutdown=args.shutdown, clickers=clickers)
            if args.wifi:
                from .listener import follow
                return follow(app)
            serve(app,
                  host="127.0.0.1", port=8080, threads=4, max_request_body_size=4096)
    finally:
        owner.db.close()


if __name__ == "__main__":
    main()
