import argparse
from getpass import getpass
from pathlib import Path

from waitress import serve
from werkzeug.security import generate_password_hash

from .feed import display_feed
from .owner import Owner, initialize
from .web import create_app


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--init", action="store_true")
    parser.add_argument("--db", type=Path, default=Path(".local/score.sqlite"))
    parser.add_argument("--display-socket", type=Path)
    parser.add_argument("--wifi", action="store_true", help="Follow the Pi network helper")
    args = parser.parse_args()
    if args.init:
        password = getpass("Choose local operator passphrase (12+ characters): ")
        if len(password) < 12 or getpass("Repeat: ") != password:
            parser.error("Passphrase too short or mismatch")
        args.db.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        initialize(args.db, generate_password_hash(password))
        return
    owner = Owner(args.db)
    try:
        with display_feed(args.display_socket, owner):
            app = create_app(owner, panel_mode=args.display_socket is not None)
            if args.wifi:
                from .listener import follow
                return follow(app)
            serve(app,
                  host="127.0.0.1", port=8080, threads=4, max_request_body_size=4096)
    finally:
        owner.db.close()


if __name__ == "__main__":
    main()
