from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from deploy import boot


class BootTests(unittest.TestCase):
    def setUp(self):
        scope = {"__name__": "bundle_check"}
        exec(compile(boot.build(), "boot", "exec"), scope)
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in scope["HASHES"]:
            (root / name).write_bytes((Path("deploy") / name).read_bytes())
        self.original = b'PADEL_HOME="synthetic"\nPADEL_CHANNEL=6\nPADEL_REHEARSAL=1\n'
        self.enterContext(patch.multiple(boot, BOOT=root, SYSTEM=root,
            HELPER=root / "network.py", DHCP=root / "padel-dhcp.conf",
            CONFIG=root / "config", BACKUP=root / "backup", HASHES=scope["HASHES"]))
        boot.CONFIG.write_bytes(self.original)
        self.enterContext(patch.object(Path, "is_mount", return_value=True))
        self.enabled = False
        self.actions = []
        self.routes = "default via 192.168.1.1\n192.168.1.0/24 dev wlan0"
        self.enterContext(patch.object(boot, "run", side_effect=self.fake))

    def fake(self, *args):
        if args[:2] == ("systemctl", "show"):
            if args[4] == "UnitFileState" and args[2] != boot.NETWORK:
                return "static"
            return {"ActiveState": "inactive", "DropInPaths": "",
                    "UnitFileState": "enabled" if self.enabled else "disabled",
                    "FragmentPath": str(boot.SYSTEM / args[2])}[args[4]]
        if args[0] == "systemctl":
            self.actions.append(args[1:])
            self.enabled = args[1] == "enable"
        if args[0] == "ip":
            return self.routes
        if args[0] == "nmcli":
            return {"GENERAL.CONNECTION": "synthetic", "NAME": "synthetic\npadel-court",
                    "IP4.ADDRESS": "192.168.1.7/24"}[args[args.index("-g") + 1]]
        return ""

    def test_reject_enabled_restore_timer(self):
        def unexpected(unit, key):
            if unit == "padel-restore.timer" and key == "UnitFileState":
                return "enabled"
            return self.fake("systemctl", "show", unit, "-p", key)

        with patch.object(boot, "prop", side_effect=unexpected):
            with self.assertRaises(SystemExit):
                boot.enable()
        self.assertEqual(self.actions, [])

    def test_enable_without_start_and_reverse(self):
        boot.enable()
        self.assertEqual(boot.BACKUP.read_bytes(), self.original)
        self.assertEqual(boot.CONFIG.read_bytes(), self.original.replace(b"=1", b"=0"))
        self.assertEqual(boot.CONFIG.stat().st_mode & 0o777, 0o600)
        boot.disable()
        self.assertEqual(boot.CONFIG.read_bytes(), self.original)
        self.assertEqual(self.actions, [("enable", boot.NETWORK), ("disable", boot.NETWORK)])

    def test_refuse_marker_changed_helper_or_conflict(self):
        marker = boot.BOOT / "PADEL.OFF"
        marker.touch()
        with self.assertRaises(SystemExit):
            boot.enable()
        marker.unlink()
        self.routes += "\n10.42.0.0/16 dev eth0"
        with self.assertRaises(SystemExit):
            boot.enable()
        self.routes = ""
        boot.HELPER.write_bytes(b"changed")
        with self.assertRaises(SystemExit):
            boot.enable()
        self.assertFalse(boot.BACKUP.exists())
        self.assertEqual(self.actions, [])

    def test_rollback_on_config_failure(self):
        with patch.object(boot, "write_config", side_effect=[OSError(), None]):
            with self.assertRaises(OSError):
                boot.enable()
        self.assertFalse(self.enabled)
        self.assertEqual(boot.CONFIG.read_bytes(), self.original)

    def test_preserve_changed_config(self):
        boot.enable()
        boot.CONFIG.write_bytes(b"changed")
        with self.assertRaises(SystemExit):
            boot.disable()
        self.assertEqual(boot.CONFIG.read_bytes(), b"changed")
