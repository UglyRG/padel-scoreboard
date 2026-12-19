"""One serialized writer. Each command and its receipt share a transaction."""
import json
import re
import sqlite3
import time
import uuid
from dataclasses import asdict
from threading import Lock

from .engine import Match, change_threshold, point, restore_point


class Conflict(Exception):
    pass


def encode(match):
    return json.dumps(asdict(match)) if match else None


def decode(raw):
    if raw is None:
        return None
    data = json.loads(raw)
    for name in ("games", "points"):
        data[name] = tuple(data[name])
    data["sets"] = tuple(map(tuple, data["sets"]))
    for pair in (*data["sets"], data["games"], data["points"]):
        if len(pair) != 2 or any(type(n) is not int or n < 0 for n in pair):
            raise ValueError("Invalid stored score")
    match = Match(**data)
    match.labels  # Verify point labels before accepting a restore.
    return match


def initialize(path, password_hash, *, brightness=30):
    if type(brightness) is not int or not 1 <= brightness <= 40:
        raise ValueError("Invalid initial brightness")
    path.touch(mode=0o600, exist_ok=False)
    db = sqlite3.connect(path)
    try:
        with db:
            db.executescript("""
                BEGIN;
                CREATE TABLE state(id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER,
                    match_id TEXT, snapshot TEXT, brightness INTEGER, password_hash TEXT);
                CREATE TABLE history(seq INTEGER PRIMARY KEY, snapshot TEXT NOT NULL);
                CREATE TABLE receipts(event_id TEXT PRIMARY KEY, payload TEXT, revision INTEGER);
            """)
            db.execute("INSERT INTO state VALUES(1,0,'idle',NULL,?,?)", (brightness, password_hash))
    finally:
        db.close()


class Owner:
    def __init__(self, path):
        self.lock = Lock()
        self.previous = None
        self.changed = time.monotonic()
        self.db = sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True,
                                  check_same_thread=False)
        try:
            self.db.execute("PRAGMA synchronous=FULL")
            if self.db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise ValueError("Database check failed")
            row = self.db.execute("SELECT password_hash FROM state WHERE id=1").fetchone()
            if not row:
                raise ValueError("State missing")
            self.password_hash = row[0]
            self.read()
        except Exception:
            self.db.close()
            raise

    def _read(self):
        rev, mid, raw, brightness = self.db.execute(
            "SELECT revision, match_id, snapshot, brightness FROM state WHERE id=1").fetchone()
        if (mid == "idle") != (raw is None):
            raise ValueError("Invalid saved match")
        return rev, mid, decode(raw), brightness

    def read(self):
        with self.lock:
            rev, mid, match, brightness = self._read()
            return dict(revision=rev, match_id=mid, brightness=brightness,
                        match=match, previous=self.previous, elapsed=time.monotonic()-self.changed,
                        undo=bool(self.db.execute("SELECT 1 FROM history LIMIT 1").fetchone()))

    def submit(self, action, data):
        event = data.get("event_id")
        if not isinstance(event, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{12,80}", event):
            raise ValueError("Invalid event ID")
        payload = json.dumps([action, data], sort_keys=True)
        with self.lock:
            with self.db:
                sql = self.db.execute
                sql("BEGIN IMMEDIATE")
                receipt = sql("SELECT payload, revision FROM receipts WHERE event_id=?",
                              (event,)).fetchone()
                if receipt:
                    if receipt[0] != payload:
                        raise Conflict("Event ID already used")
                    return receipt[1]
                rev, mid, match, brightness = self._read()
                if (type(data.get("revision")) is not int or data["revision"] != rev
                        or data.get("match_id") != mid):
                    raise Conflict("Score changed. Review before trying again.")
                previous = match
                if action == "match/new":
                    if data.get("confirm") is not True:
                        raise ValueError("Confirm the new match")
                    match = Match(data.get("first_server"), data.get("best_of", 3),
                                  data.get("golden", False), data.get("default_at", 7))
                    mid = uuid.uuid4().hex
                    sql("DELETE FROM history")
                elif action == "brightness":
                    brightness = data.get("brightness")
                    if type(brightness) is not int or not 1 <= brightness <= 100:
                        raise ValueError("Brightness must be 1–100")
                elif match is None:
                    raise ValueError("Start a match first")
                elif action == "point":
                    match = point(match, data.get("team"))
                    sql("INSERT INTO history(snapshot) VALUES(?)", (encode(previous),))
                elif action == "undo":
                    row = sql("SELECT seq,snapshot FROM history ORDER BY seq DESC LIMIT 1").fetchone()
                    if not row:
                        raise ValueError("No points to undo")
                    match = restore_point(match, decode(row[1]))
                    sql("DELETE FROM history WHERE seq=?", (row[0],))
                elif action == "match/tiebreak":
                    match = change_threshold(match, data.get("at"))
                else:
                    raise ValueError("Unknown command")
                sql("UPDATE state SET revision=?, match_id=?, snapshot=?, brightness=? WHERE id=1",
                    (rev+1, mid, encode(match), brightness))
                sql("INSERT INTO receipts VALUES(?,?,?)", (event, payload, rev+1))
            if action != "brightness":
                self.previous = previous if action == "point" else None
                self.changed = time.monotonic()
            return rev+1
