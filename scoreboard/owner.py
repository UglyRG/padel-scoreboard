"""One serialized writer. Each command and its receipt share a transaction."""
import json
import re
import sqlite3
import time
import uuid
from dataclasses import asdict, replace
from threading import RLock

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
        self.lock = RLock()
        self.shutdown = None
        self.previous = None
        self.undone = False
        self.changed = time.monotonic()
        self.match_started = self.changed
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

    def set_credential(self, credential):
        """Offline setup only. Leave the score, history and receipts intact."""
        with self.lock:
            with self.db:
                self.db.execute("UPDATE state SET password_hash=? WHERE id=1", (credential,))
            self.password_hash = credential

    def _read(self):
        rev, mid, raw, brightness = self.db.execute(
            "SELECT revision, match_id, snapshot, brightness FROM state WHERE id=1").fetchone()
        if (mid == "idle") != (raw is None):
            raise ValueError("Invalid saved match")
        return rev, mid, decode(raw), brightness

    def read(self):
        with self.lock:
            rev, mid, match, brightness = self._read()
            now = time.monotonic()
            goodbye = self.shutdown is not None and now - self.shutdown_started < 3
            return dict(revision=rev, match_id=mid, brightness=brightness,
                        undone=self.undone,
                        shutdown=self.shutdown, goodbye=goodbye,
                        match=match, previous=self.previous, elapsed=now-self.changed,
                        undo=bool(self.db.execute("SELECT 1 FROM history LIMIT 1").fetchone()))

    def request_shutdown(self, data, schedule):
        with self.lock:
            rev, mid, _, _ = self._read()
            if (type(data["revision"]) is not int or data["revision"] != rev
                    or data["match_id"] != mid):
                raise Conflict("Score changed. Review before shutting down.")
            if not self.shutdown:
                # All earlier writes have committed. Block every writer while
                # scheduling and keep them blocked even if the reply is lost.
                self.shutdown = schedule()
                self.shutdown_started = time.monotonic()

    def click(self, team, pressed_at, *, undo=False):
        """Serialize a physical press with phone actions, including match replacement."""
        with self.lock:
            if self.shutdown or pressed_at < self.match_started:
                return None
            revision, mid, match, _ = self._read()
            if match is None:
                return None
            data = dict(revision=revision, match_id=mid, event_id=uuid.uuid4().hex)
            if undo:
                if pressed_at < self.changed:
                    return None
                row = self.db.execute(
                    "SELECT snapshot FROM history ORDER BY seq DESC LIMIT 1").fetchone()
                if not row:
                    return None
                # Replay the last rally from the saved snapshot. This also handles
                # game/set wins and old databases. A later rule change is allowed.
                replay = point(decode(row[0]), team)
                if replace(replay, override=match.override) != match:
                    return None
                applied = self.submit("undo", data)
                self.undone = True
                return applied
            if match.winner is not None:
                return None
            return self.submit("point", dict(data, team=team))

    def submit(self, action, data):
        event = data.get("event_id")
        if not isinstance(event, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{12,80}", event):
            raise ValueError("Invalid event ID")
        payload = json.dumps([action, data], sort_keys=True)
        with self.lock:
            if self.shutdown:
                raise Conflict("Shutdown requested. Scoring is locked.")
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
                self.undone = False
                self.previous = previous if action == "point" else None
                self.changed = time.monotonic()
                if action == "match/new":
                    self.match_started = self.changed
            return rev+1
