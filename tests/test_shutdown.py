import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from werkzeug.security import generate_password_hash

from deploy import poweroff
from scoreboard import power
from scoreboard.feed import packet
from scoreboard.owner import Owner, initialize
from scoreboard.web import create_app
from tests.test_app import event, PASSWORD, ORIGIN


class ShutdownTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "game.sqlite"
        initialize(self.path, generate_password_hash(PASSWORD))
        self.owner = Owner(self.path)
        self.addCleanup(self.owner.db.close)
        self.schedule = Mock(return_value="scheduled")
        self.client = create_app(self.owner, shutdown=self.schedule).test_client()
        self.data = dict(confirm=True, revision=0, match_id="idle")
        self.headers = ORIGIN

    def login(self):
        reply = self.client.post("/api/login", json=dict(password=PASSWORD), headers=ORIGIN)
        self.headers = {**ORIGIN, "X-CSRF": reply.json["token"]}

    def post(self, **fields):
        return self.client.post("/api/shutdown", json={**self.data, **fields}, headers=self.headers)

    def test_permissions(self):
        self.assertEqual(self.post().status_code, 403)
        self.login()
        valid = self.headers
        for key in valid:
            self.headers = {key: valid[key]}
            self.assertEqual(self.post().status_code, 403)
        self.headers = valid
        self.assertNotEqual(self.client.get("/api/shutdown").status_code, 200)
        for fields in [dict(confirm=1), dict(confirm=False), dict(command="other")]:
            self.assertEqual(self.post(**fields).status_code, 400)
        self.assertEqual(self.post(revision=1).status_code, 409)
        self.assertEqual(self.post(match_id="other").status_code, 409)
        self.schedule.assert_not_called()
        self.client = create_app(self.owner).test_client()
        self.login()
        self.assertNotIn(b'id="shutdown"', self.client.get("/").data)
        self.assertEqual(self.post().status_code, 404)

    def test_shutdown_preserves_history_and_locks_all_writers(self):
        self.login()
        self.owner.submit("match/new", event(self.owner, first_server=0, confirm=True))
        self.owner.submit("point", event(self.owner, team=1))
        self.assertEqual(self.post().status_code, 409)
        self.data = event(self.owner, confirm=True)
        del self.data["event_id"]
        with patch("scoreboard.owner.time.monotonic", return_value=100) as clock:
            reply = self.post().json
            self.assertEqual(reply["shutdown"], "scheduled")
            frame = packet(self.owner.read())[1:]
            self.assertIn(3, frame)
            self.assertEqual(frame, b"".join(map(bytes, reply["frame"])))
            clock.return_value = 103
            self.assertFalse(self.post().json["goodbye"])
            self.assertEqual(packet(self.owner.read())[1:], bytes(2048))
        self.schedule.assert_called_once_with()
        self.assertEqual(self.client.post("/api/undo", json=event(self.owner),
                                          headers=self.headers).status_code, 409)
        self.owner.db.close()
        restored = Owner(self.path)
        self.addCleanup(restored.db.close)
        self.assertEqual(restored.read()["match"].points, (0, 1))
        restored.submit("undo", event(restored))
        self.assertEqual(restored.read()["match"].points, (0, 0))

    def test_unavailable_then_lost_reply(self):
        self.login()
        self.schedule.side_effect = [OSError(), "unknown"]
        self.assertEqual(self.post().status_code, 503)
        self.assertFalse(self.owner.read()["shutdown"])
        self.assertEqual(self.post().json["shutdown"], "unknown")
        self.assertEqual(self.post().json["shutdown"], "unknown")
        self.assertEqual(self.schedule.call_count, 2)

    @patch("scoreboard.power.socket.socket")
    def test_socket_protocol(self, factory):
        client = factory.return_value.__enter__.return_value
        client.recv.side_effect = [b"Y", b"N", b"", TimeoutError()]
        self.assertEqual(power.schedule(), "scheduled")
        client.sendall.assert_called_once_with(b"POWER\n")
        with self.assertRaises(OSError):
            power.schedule()
        self.assertEqual(power.schedule(), "unknown")
        self.assertEqual(power.schedule(), "unknown")

    @patch("deploy.poweroff.subprocess.run")
    def test_only_fixed_timer(self, run):
        client = Mock()
        client.recv.return_value = b"OTHER\n"
        poweroff.handle(client)
        run.assert_not_called()
        client.recv.return_value = b"POWER\n"
        run.return_value.returncode = 0
        poweroff.handle(client)
        client.sendall.assert_called_with(b"Y")
        command = run.call_args.args[0]
        self.assertIn("--on-active=6s", command)
        self.assertEqual(command[-3:], ["/usr/bin/systemctl", "--no-block", "poweroff"])
