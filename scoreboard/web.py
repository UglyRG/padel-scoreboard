import secrets
import sqlite3
import time
from collections import deque
from dataclasses import asdict
from datetime import timedelta
from threading import Lock

from flask import Flask, abort, jsonify, render_template, request, session
from werkzeug.security import check_password_hash

from .display import state_frame, PALETTE
from . import power
from .feed import NATIVE_LIMIT
from .hub75 import LIMIT
from .owner import Conflict


FIELDS = {
    "point": {"team"},
    "undo": set(),
    "match/new": {"confirm", "first_server", "best_of", "golden", "default_at"},
    "match/tiebreak": {"at"},
    "brightness": {"brightness"},
}


def create_app(owner, panel_mode=False, *, native=False, shutdown=None, clickers=None):
    pin_mode = owner.password_hash.startswith("pin:")
    limit = NATIVE_LIMIT if native else LIMIT if panel_mode else None
    app = Flask(__name__)
    app.config.update(SECRET_KEY=secrets.token_bytes(32), TRUSTED_HOSTS=["127.0.0.1", "localhost"],
                      MAX_CONTENT_LENGTH=4096, SESSION_COOKIE_SAMESITE="Strict",
                      PERMANENT_SESSION_LIFETIME=timedelta(hours=6))
    attempts = deque()
    gate = Lock()

    @app.after_request
    def headers(response):
        response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.before_request
    def verify():
        if "NETWORK_HOST" in app.config and request.host != app.config["NETWORK_HOST"]:
            abort(400)
        if request.method == "POST":
            if request.headers.get("Origin") != request.host_url.rstrip("/") or not request.is_json:
                abort(403)
            if request.path != "/api/login":
                if not session.get("token") or request.headers.get("X-CSRF") != session["token"]:
                    abort(403)
            if not isinstance(request.json, dict):
                abort(400)

    @app.get("/")
    def index():
        return render_template("index.html", panel_limit=limit, pin_mode=pin_mode,
                               shutdown=shutdown is not None,
                               simulation=shutdown is power.simulate)

    @app.post("/api/login")
    def login():
        password = request.json.get("password")
        if not isinstance(password, str):
            abort(400)
        with gate:
            now = time.monotonic()
            while attempts and attempts[0] < now - 60:
                attempts.popleft()
            if len(attempts) >= 5:
                return jsonify(error="Wait one minute and retry"), 429
            if not check_password_hash(owner.password_hash.removeprefix("pin:"), password):
                attempts.append(time.monotonic())
                return jsonify(error="Incorrect PIN" if pin_mode else "Invalid passphrase"), 403
            attempts.clear()
        session.clear()
        session["token"] = secrets.token_hex(24)
        return state()

    @app.post("/api/logout")
    def logout():
        session.clear()
        return state()

    @app.get("/api/state")
    def state(applied=None):
        data = owner.read()
        if clickers and session.get("token"):
            data["clickers"] = clickers()
        if limit:
            data["brightness"] = min(limit, data["brightness"])
        frame = state_frame(data)
        match = data.pop("match")
        del data["elapsed"], data["previous"]
        if match:
            data["match"] = dict(asdict(match), labels=match.labels, server=match.server,
                                 winner=match.winner, at=match.at, tiebreak=match.tiebreak)
        return jsonify(**data, frame=[list(row) for row in frame], palette=PALETTE,
                       token=session.get("token"), applied=applied)

    @app.post("/api/shutdown")
    def shutdown_request():
        if shutdown is None:
            abort(404)
        data = request.json
        if set(data) != {"confirm", "match_id", "revision"} or data["confirm"] is not True:
            return jsonify(error="Confirm shutdown first."), 400
        try:
            owner.request_shutdown(data, shutdown)
        except Conflict as exc:
            return jsonify(error=str(exc)), 409
        except OSError:
            return jsonify(error="Shutdown unavailable. Leave power connected."), 503
        return state()

    @app.post("/api/<path:action>")
    def command(action):
        if action not in FIELDS or request.json.keys() - FIELDS[action] - {
                "event_id", "revision", "match_id"}:
            return jsonify(error="Unknown action or fields"), 400
        if action == "brightness" and limit and not (
                type(request.json.get("brightness")) is int and 1 <= request.json["brightness"] <= limit):
            return jsonify(error=f"Choose brightness from 1 to {limit}"), 400
        try:
            return state(owner.submit(action, request.json))
        except Conflict as exc:
            return jsonify(error=str(exc)), 409
        except ValueError as exc:
            return jsonify(error=str(exc)), 400

    @app.errorhandler(sqlite3.Error)
    def storage_error(_):
        return jsonify(error="Storage unavailable. Check score before retrying."), 503

    return app
