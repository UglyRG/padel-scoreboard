import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from werkzeug.security import generate_password_hash

from scoreboard.main import hash_pin, main
from scoreboard.owner import Owner, initialize
from scoreboard.web import create_app
from tests.test_app import event, ORIGIN, PASSWORD


class PinTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "game.sqlite"

    def setup_pin(self, option, repeat="0123"):
        with patch("sys.argv", ["scoreboard", option, "--db", str(self.path)]), \
                patch("scoreboard.main.getpass", side_effect=["0123", repeat]):
            main()

    def open_app(self):
        owner = Owner(self.path)
        self.addCleanup(owner.db.close)
        return owner, create_app(owner).test_client()

    def login(self, client, value):
        return client.post("/api/login", json={"password": value}, headers=ORIGIN)

    def test_exact_digits_and_matching_confirmation(self):
        for invalid in ("", "123", "12345", " 123", "12a4", "１２３４", "1234\n"):
            with self.assertRaises(ValueError):
                hash_pin(invalid)
        with patch("sys.stderr"), self.assertRaises(SystemExit):
            self.setup_pin("--init", "3210")
        self.assertFalse(self.path.exists())

    def test_new_pin_and_rate_limit(self):
        self.setup_pin("--init")
        owner, client = self.open_app()
        self.assertNotEqual(owner.password_hash, "pin:0123")
        self.assertIn(b'inputmode="numeric"', client.get("/").data)
        self.assertEqual(self.login(client, "0123").status_code, 200)
        for _ in range(5):
            self.assertEqual(self.login(client, "123").status_code, 403)
        self.assertEqual(self.login(client, "0123").status_code, 429)

    def test_legacy_and_conversion(self):
        initialize(self.path, generate_password_hash(PASSWORD))
        owner, client = self.open_app()
        self.assertNotIn(b'inputmode="numeric"', client.get("/").data)
        self.assertEqual(self.login(client, PASSWORD).status_code, 200)
        owner.submit("match/new", event(owner, first_server=0, confirm=True))
        owner.submit("point", event(owner, team=1))
        owner.db.close()
        self.setup_pin("--set-pin")
        owner, client = self.open_app()
        self.assertEqual(self.login(client, PASSWORD).status_code, 403)
        self.assertEqual(self.login(client, "0123").status_code, 200)
        self.assertEqual(owner.read()["match"].points, (0, 1))
        owner.submit("undo", event(owner))
        self.assertEqual(owner.read()["match"].points, (0, 0))
