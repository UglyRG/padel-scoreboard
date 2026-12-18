import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from deploy import stage


class StageTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        scope = {"__name__": "bundle_check"}
        exec(compile(stage.build(), "bundle", "exec"), scope)
        self.assertEqual(set(scope["PAYLOAD"]), set(stage.FILES))
        for name in stage.FILES:
            self.assertEqual(scope["PAYLOAD"][name], (Path("deploy") / name).read_bytes())
        self.enterContext(patch.multiple(stage, PAYLOAD=scope["PAYLOAD"],
            PROFILE=self.root / "profile", CONFIG=self.root / "settings",
            LIB=self.root / "lib", SYSTEM=self.root, DHCP=self.root / "padel-dhcp.conf"))
        self.enterContext(patch.object(os, "geteuid", return_value=0))
        self.enterContext(patch.object(os, "umask"))
        self.enterContext(patch.object(stage.secrets, "token_hex", return_value="a"*32))
        self.enterContext(patch.object(Path, "read_text", return_value="0"))
        self.enterContext(patch.object(Path, "exists", return_value=False))
        self.enterContext(patch.dict(os.environ, PADEL_EXPECTED_HOME="192.168.1.7/24"))
        self.calls = []
        self.enterContext(patch.object(stage, "run", side_effect=self.fake))

    def fake(self, *args):
        self.calls.append(args)
        if "device" in args:
            return "100 (connected)\nsynthetic-home\n192.168.1.7/24"
        if "NAME" in args:
            return "synthetic-home" if "--active" in args or "connection" in args else "padel-court"
        if "LoadState" in args:
            return "not-found"
        if "UnitFileState" in args:
            return "disabled"
        return ""

    def test_inactive_only(self):
        stage.install()
        profile = stage.PROFILE.read_bytes()
        for field in (b"autoconnect=false", b"mode=ap", b"channel=6",
                      b"method=manual", b"address1=10.42.0.1/24", b"method=disabled"):
            self.assertIn(field, profile)
        security = profile.split(b"[wifi-security]\n", 1)[1].split(b"\n\n", 1)[0]
        self.assertEqual([line for line in security.splitlines() if not line.startswith(b"psk=")],
                         [b"key-mgmt=wpa-psk", b"proto=rsn;", b"pairwise=ccmp;",
                          b"group=ccmp;", b"pmf=1"])
        self.assertIn(b"PADEL_REHEARSAL=1", stage.CONFIG.read_bytes())
        self.assertEqual([cmd for cmd in self.calls if "start" in cmd],
                         [("systemctl", "start", "padel-restore.timer")])
        self.assertFalse(any({"enable", "up", "down", "delete"} & set(cmd)
                             for cmd in self.calls))

    def test_refuse_unverified_home(self):
        for expected in ("", "192.168.1.8/24"):
            with patch.dict(os.environ, PADEL_EXPECTED_HOME=expected):
                with self.assertRaises(SystemExit):
                    stage.install()
                self.assertFalse(stage.LIB.is_dir())

    def test_refuse_existing_destination(self):
        stage.CONFIG.write_bytes(b"existing")
        with self.assertRaises(SystemExit):
            stage.install()
        self.assertEqual(stage.CONFIG.read_bytes(), b"existing")
        self.assertFalse(stage.LIB.is_dir())
