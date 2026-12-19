import argparse
from getpass import getpass
from pathlib import Path

from waitress import serve
from werkzeug.security import generate_password_hash

from .feed import NATIVE_LIMIT, display_feed
from .owner import Owner, initialize
from .web import create_app


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--init", action="store_true")
    parser.add_argument("--db", type=Path, default=Path(".local/score.sqlite"))
    parser.add_argument("--display-socket", type=Path)
    parser.add_argument("--wifi", action="store_true", help="Follow the Pi network helper")
    parser.add_argument("--native-panel", action="store_true",
                        help="Use the 40 percent native worker profile")
    args = parser.parse_args()
    if args.native_panel and not (args.init or args.display_socket):
        parser.error("--native-panel requires --init or --display-socket")
    if args.init:
        password = getpass("Choose local operator passphrase (12+ characters): ")
        if len(password) < 12 or getpass("Repeat: ") != password:
            parser.error("Passphrase too short or mismatch")
        args.db.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        initialize(args.db, generate_password_hash(password),
                   brightness=NATIVE_LIMIT if args.native_panel else 30)
        return
    owner = Owner(args.db)
    try:
        with display_feed(args.display_socket, owner, native=args.native_panel):
            app = create_app(owner, panel_mode=args.display_socket is not None,
                             native=args.native_panel)
            if args.wifi:
                from .listener import follow
                return follow(app)
            serve(app,
                  host="127.0.0.1", port=8080, threads=4, max_request_body_size=4096)
    finally:
        owner.db.close()


if __name__ == "__main__":
    main()
