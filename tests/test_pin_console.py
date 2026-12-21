import hashlib
import socket
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from deploy.pin_console import DIGEST, SUPERVISOR


class ConsoleTests(unittest.TestCase):
    def exercise(self, payload):
        source = Path("deploy/poweroff.py").read_bytes()
        self.assertEqual(hashlib.sha256(source).hexdigest(), DIGEST)
        program = "__name__ = 'helper'\n" + source.decode() + SUPERVISOR
        peers = []

        def start(*args, **kwargs):
            self.assertEqual(kwargs["user"], 999)
            self.assertEqual(kwargs["extra_groups"], [])
            peer = socket.fromfd(kwargs["pass_fds"][0], socket.AF_UNIX, socket.SOCK_STREAM)
            self.addCleanup(peer.close)
            peers.append(peer)
            peer.sendall(payload)
            peer.shutdown(socket.SHUT_WR)
            return Mock()

        with patch("pwd.getpwnam", return_value=Mock(pw_uid=999, pw_gid=999)), \
                patch.dict("os.environ", SUDO_UID="999"), \
                patch("subprocess.Popen", side_effect=start), \
                patch("subprocess.run", return_value=Mock(returncode=0)) as run:
            exec(program, {})
        return peers[0].recv(1), run

    def test_request(self):
        reply, run = self.exercise(b"POWER\n")
        self.assertEqual(reply, b"Y")
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0][-1], "poweroff")

    def test_exit_without_request(self):
        reply, run = self.exercise(b"")
        self.assertEqual(reply, b"")
        run.assert_not_called()
