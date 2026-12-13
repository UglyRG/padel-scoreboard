"""Exercise the actual Waitress entry point with disposable state, no GPIO."""
import http.cookiejar
import json
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import contextmanager
from urllib.request import build_opener, HTTPCookieProcessor, Request

from werkzeug.security import generate_password_hash

from scoreboard.owner import initialize

URL = "http://127.0.0.1:8080"


@unittest.skipUnless(__name__ == "__main__", "Run separately with port 8080 free")
class ServerTrial(unittest.TestCase):
    @contextmanager
    def server(self):
        with socket.socket() as check:
            check.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            check.bind(("127.0.0.1", 8080))
        self.browser = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.token = ""
        with subprocess.Popen([sys.executable, "-m", "scoreboard.main",
                               "--db", str(self.db), "--display-socket", str(self.feed)]) as proc:
            try:
                for _ in range(150):
                    if proc.poll() is not None:
                        self.fail("Server failed to start")
                    if self.feed.exists():
                        try:
                            with socket.create_connection(("127.0.0.1", 8080), timeout=1):
                                break
                        except OSError:
                            pass
                    time.sleep(0.1)
                else:
                    self.fail("Startup timed out")
                for path in ("/", "/static/app.js", "/static/style.css"):
                    with self.browser.open(URL + path, timeout=5) as response:
                        self.assertTrue(response.read())
                state = self.post("login", {"password": self.password})
                self.token = state["token"]
                yield state
            finally:
                if proc.poll() is None:
                    proc.send_signal(signal.SIGINT)
                    try:
                        proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        raise
        self.assertFalse(self.feed.exists())
        self.assertEqual(proc.returncode, 0)

    def post(self, path, body):
        req = Request(URL + "/api/" + path, json.dumps(body).encode(),
                      {"Origin": URL, "Content-Type": "application/json", "X-CSRF": self.token})
        with self.browser.open(req, timeout=15) as response:
            return json.load(response)

    def test_scoring_restart(self):
        def event(state, **fields):
            return dict(revision=state["revision"], match_id=state["match_id"],
                        event_id=secrets.token_hex(16), **fields)

        with tempfile.TemporaryDirectory() as tmp:
            self.db = Path(tmp)/"trial.sqlite"
            self.feed = Path(tmp)/"feed"
            self.password = secrets.token_hex(24)
            initialize(self.db, generate_password_hash(self.password))
            with self.server() as idle:
                state = self.post("match/new", event(idle, first_server=0, confirm=True))
                point = event(state, team=0)
                scored = self.post("point", point)
                self.assertEqual(scored["match"]["labels"], ["15", "0"])
                with socket.socket(socket.AF_UNIX) as client:
                    client.settimeout(4)
                    client.connect(str(self.feed))
                    frame = client.recv(2049, socket.MSG_WAITALL)
                    self.assertEqual(frame, bytes([30] + sum(scored["frame"], [])))
            with self.server() as restored:
                self.assertEqual(restored["match"], scored["match"])
                self.assertEqual(self.post("point", point)["revision"], scored["revision"])
                undone = self.post("undo", event(restored))
                self.assertEqual(undone["match"], state["match"])


if __name__ == "__main__":
    unittest.main()
