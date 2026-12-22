import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, call

from deploy import startup as s


class StartupTests(unittest.TestCase):
    def test_build(self):
        scope = {"__name__":"test", "__file__":str(s.HERE/"setup.py")}
        exec(s.build(),scope)
        for name in s.NAMES:
            self.assertEqual(scope["HASHES"][name],hashlib.sha256((s.HERE/name).read_bytes()).hexdigest())
        self.assertEqual(scope["HASHES"]["padel-poweroff.py"],
                         hashlib.sha256((s.HERE/"poweroff.py").read_bytes()).hexdigest())
        unit = (s.HERE/s.APP).read_text()
        self.assertNotIn("network-online",unit)
        for text in ["User=argyris","Restart=on-failure","--clickers","--wifi","--allow-shutdown",
                     "RuntimeDirectoryMode=0700","KillSignal=SIGINT","PADEL.OFF"]:
            self.assertIn(text,unit)
        display = (s.HERE/s.PANEL).read_text()
        self.assertIn("After="+s.APP,display)
        self.assertIn("BindsTo="+s.APP,display)
        self.assertNotIn("RuntimeMaxSec", display)
        self.assertIn("ExecCondition=/usr/bin/test -S", display)

    def test_validator_warning_fails_even_with_zero_exit(self):
        with patch.object(s.subprocess,"run") as verify:
            verify.return_value.returncode = 0
            verify.return_value.stderr = "Unknown key"
            with self.assertRaisesRegex(SystemExit,"Unknown key"):
                s.validate_units(["mock.service"])

    def test_install_failure_reverts_only_created_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            a,b = folder/"new",folder/"existing"
            b.write_text("original")
            with patch.object(s,"check"),patch.object(s,"run") as run, \
                    patch.object(s,"UNITS",folder),patch.object(s,"LIB",folder), \
                    patch.object(s,"SOURCES",{a:b,b:b}),patch.object(s,"contents",return_value=b"data"), \
                    patch.object(s.stat,"S_ISDIR",return_value=True),patch.object(s,"require"):
                with self.assertRaises(FileExistsError):
                    s.install()
                self.assertFalse(a.exists())
                self.assertEqual(b.read_text(),"original")
                run.assert_has_calls([call("systemctl","daemon-reload"),call("groupdel",s.GROUP)])

    def test_manual_interrupt_stops_all(self):
        with patch.object(s,"verify_files"),patch.object(s,"idle"), \
                patch.object(s,"prop",side_effect=lambda n,k:"disabled" if k=="UnitFileState" else "active"), \
                patch.object(s,"run",return_value="throttled=0x0") as run, \
                patch.object(Path,"read_text",return_value="home"),patch.object(Path,"exists",return_value=False), \
                patch("builtins.input",side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                s.manual()
            run.assert_called_with("systemctl","stop",s.APP,s.PANEL,s.POWER)
            self.assertNotIn(call("systemctl","enable",s.APP),run.call_args_list)
