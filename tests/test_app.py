import sqlite3
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from werkzeug.security import generate_password_hash

from scoreboard.owner import Conflict, Owner, initialize
from scoreboard.web import create_app

PASSWORD = "synthetic fixture"
ORIGIN = {"Origin": "http://localhost"}


def event(owner, **data):
    state = owner.read()
    return dict(event_id=uuid4().hex, revision=state["revision"],
                match_id=state["match_id"], **data)


class AppTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "game.sqlite"
        initialize(self.path, generate_password_hash(PASSWORD))
        self.owner = Owner(self.path)
        self.addCleanup(lambda: self.owner.db.close())
        self.send("match/new", first_server=1, confirm=True)

    def send(self, action, **data):
        return self.owner.submit(action, event(self.owner, **data))

    def reopen(self):
        self.owner.db.close()
        self.owner = Owner(self.path)

    def test_restart_and_receipt(self):
        payload = event(self.owner, team=0)
        self.owner.submit("point", payload)
        self.send("brightness", brightness=44)
        self.send("match/tiebreak", at=6)
        self.reopen()
        self.assertEqual(self.owner.submit("point", payload), 2)
        self.assertEqual(self.owner.read()["match"].points, (1, 0))
        self.send("undo")
        self.reopen()
        self.owner.submit("point", payload)
        state = self.owner.read()
        self.assertEqual(state["match"].points, (0, 0))
        self.assertEqual(state["match"].at, 6)
        self.assertEqual(state["brightness"], 44)
        self.assertFalse(state["undo"])
        with self.assertRaises(Conflict):
            self.owner.submit("point", dict(payload, team=1))

    def test_race(self):
        commands = [("point", event(self.owner, team=1)),
                    ("match/tiebreak", event(self.owner, at=6))]
        def run(pair):
            try:
                return self.owner.submit(*pair)
            except Conflict:
                return "stale"
        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(run, commands), [2, "stale"])
        self.assertEqual(self.owner.read()["revision"], 2)

    def test_set_override(self):
        for team in "00001111"*6:
            self.send("point", team=int(team))
        self.send("match/tiebreak", at=6)
        for _ in range(7):
            self.send("point", team=0)
        self.assertEqual(self.owner.read()["match"].at, 7)
        self.reopen()
        self.send("undo")
        m = self.owner.read()["match"]
        self.assertTrue(m.tiebreak)
        self.assertEqual(m.points, (6, 0))
        with self.assertRaises(ValueError):
            self.send("match/tiebreak", at=7)

    def test_reset_boundary(self):
        stale = event(self.owner, confirm=True, first_server=0)
        self.send("point", team=0)
        with self.assertRaises(Conflict):
            self.owner.submit("match/new", stale)
        self.send("match/new", confirm=True, first_server=0)
        self.reopen()
        with self.assertRaises(ValueError):
            self.send("undo")
        self.assertNotEqual(stale["match_id"], self.owner.read()["match_id"])

    def test_missing_corrupt(self):
        missing = self.path.with_name("missing")
        with self.assertRaises(sqlite3.Error):
            Owner(missing)
        self.assertFalse(missing.exists())
        missing.write_bytes(b"broken fixture")
        with self.assertRaises(sqlite3.Error):
            Owner(missing)
        with self.assertRaises(FileExistsError):
            initialize(self.path, "replacement")

    def test_full_store(self):
        db = self.owner.db
        pages = db.execute("PRAGMA page_count").fetchone()[0]
        db.execute(f"PRAGMA max_page_count={pages}")
        with self.assertRaises(sqlite3.OperationalError) as err:
            self.send("point", team=0, padding="x"*65536)
        self.assertEqual(err.exception.sqlite_errorcode, sqlite3.SQLITE_FULL)
        self.reopen()
        self.assertEqual(self.owner.read()["revision"], 1)
        self.assertFalse(self.owner.read()["undo"])

    def test_crash(self):
        for when, expected in (("before", 1), ("after", 2)):
            code = """
import os, sys
from pathlib import Path
from scoreboard.owner import Owner
from tests.test_app import event
owner = Owner(Path(sys.argv[1]))
if sys.argv[2] == 'before':
    owner.db.set_trace_callback(lambda stmt: os._exit(9) if stmt == 'COMMIT' else None)
owner.submit('point', event(owner, team=0))
os._exit(9)
"""
            result = subprocess.run([sys.executable, "-c", code, str(self.path), when])
            self.assertEqual(result.returncode, 9)
            self.reopen()
            self.assertEqual(self.owner.read()["revision"], expected)
            self.assertEqual(self.owner.read()["undo"], expected == 2)

    def test_http(self):
        app = create_app(self.owner)
        a, b = app.test_client(), app.test_client()
        self.assertNotIn(b"https://", a.get("/").data)
        data = event(self.owner, team=0)
        def post(client, route, payload, headers):
            return client.post("/api/"+route, json=payload, headers=headers)
        self.assertEqual(post(a, "point", data, ORIGIN).status_code, 403)
        token = post(a, "login", {"password": PASSWORD}, ORIGIN).json["token"]
        headers = dict(ORIGIN, **{"X-CSRF": token})
        self.assertEqual(post(a, "point", data, ORIGIN).status_code, 403)
        self.assertEqual(post(a, "point", data, dict(headers, Origin="http://other")).status_code, 403)
        self.assertEqual(post(b, "point", data, headers).status_code, 403)
        for action, args in [("point", dict(team=True)), ("brightness", dict(brightness=101)),
                             ("match/new", dict(first_server=0)), ("match/tiebreak", dict(at=8))]:
            self.assertEqual(post(a, action, event(self.owner, **args), headers).status_code, 400)
        for _ in range(2):
            self.assertEqual(post(a, "point", data, headers).json["applied"], 2)
        self.assertEqual(b.get("/api/state").json["match"]["labels"], ["15", "0"])
        self.assertEqual(post(a, "undo", data, headers).status_code, 400)
        stale = event(self.owner)
        stale["revision"] = data["revision"]
        self.assertEqual(post(a, "undo", stale, headers).status_code, 409)
        post(a, "logout", {}, headers)
        self.assertEqual(post(a, "undo", event(self.owner), headers).status_code, 403)
