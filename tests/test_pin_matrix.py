import hashlib
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import Mock, patch

from deploy import pin_matrix
from scoreboard.feed import packet, NATIVE_LIMIT
from scoreboard.main import hash_pin
from scoreboard.owner import initialize

class MatrixTests(unittest.TestCase):
    def test_phone_to_display(self):
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            db = Path(tmp)/"test.sqlite"
            path = Path(tmp)/"display"
            initialize(db, hash_pin("0123"))
            helper, app = socket.socketpair()
            self.addCleanup(helper.close)
            helper.settimeout(3)
            helper.sendall(b"GY")
            panel = socket.socket(socket.AF_UNIX)
            self.addCleanup(panel.close)
            panel.settimeout(3)
            def connect(*args):
                context = real_feed(*args, native=True)
                from contextlib import contextmanager
                @contextmanager
                def simulate():
                    with context as ready:
                        panel.connect(str(path))
                        self.assertEqual(len(panel.recv(2049, socket.MSG_WAITALL)),2049)
                        panel.sendall(b"R")
                        yield ready
                return simulate()
            def exercise(web, **kwargs):
                client = web.test_client()
                headers = {"Origin":"http://localhost"}
                login = client.post("/api/login",json={"password":"0123"},headers=headers)
                headers["X-CSRF"] = login.json["token"]
                reply = client.post("/api/shutdown",json=dict(confirm=True,revision=0,match_id="idle"),
                                    headers=headers)
                self.assertEqual(reply.json["shutdown"], "scheduled")
                self.assertEqual(helper.recv(8,socket.MSG_WAITALL),b"SRPOWER\n")
                for goodbye in (True,False):
                    expected = packet(dict(shutdown="scheduled",goodbye=goodbye,brightness=30),
                                      NATIVE_LIMIT)
                    for _ in range(45):
                        if panel.recv(2049,socket.MSG_WAITALL) == expected:
                            break
                    else:
                        self.fail("Missing display frame")
            from scoreboard.feed import display_feed as real_feed
            with patch("scoreboard.feed.display_feed",side_effect=lambda *a,**kw: connect(*a)), \
                    patch("scoreboard.listener.follow",side_effect=exercise), \
                    patch("signal.signal"):
                pin_matrix.serve(app.detach(),path,{"home":Mock(),"DB":db})
            self.assertFalse(path.exists())

    def test_supervisor(self):
        self.assertEqual(hashlib.sha256(Path("deploy/pin_console.py").read_bytes()).hexdigest(),
                         pin_matrix.CONSOLE)
        compile(pin_matrix.SUPERVISOR, "helper", "exec")
