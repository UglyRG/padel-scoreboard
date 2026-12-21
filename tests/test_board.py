import hashlib
import json
import os
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

from deploy import board
from scoreboard.main import hash_pin
from scoreboard.owner import Owner, initialize
from tests.test_app import event, ORIGIN
from tests.test_clickers import BLUE, ORANGE, edge, wait


class BoardTests(unittest.TestCase):
    def test_persistent_session(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory(dir="/tmp")))
        db = folder/"match.sqlite"
        initialize(db, hash_pin("0123"), brightness=40)
        owner = Owner(db)
        owner.submit("match/new", event(owner, confirm=True, first_server=0))
        owner.db.close()
        config = folder/"clickers.json"
        config.write_text(json.dumps({"Blue":BLUE,"Orange":ORANGE}))
        config.chmod(0o600)
        path = folder/"display"
        helper, app = socket.socketpair()
        self.addCleanup(helper.close)
        helper.settimeout(4)
        helper.sendall(b"GY")
        screen = self.enterContext(socket.socket(socket.AF_UNIX))
        screen.settimeout(4)
        pipes = {}
        def remote(identity):
            fd, writer = os.pipe()
            pipes[identity] = fd
            return self.enterContext(os.fdopen(writer,"wb",buffering=0))
        blue, orange = remote(BLUE), remote(ORANGE)

        from scoreboard.feed import display_feed
        from contextlib import contextmanager
        @contextmanager
        def display(*args, **kwargs):
            with display_feed(*args, **kwargs) as ready:
                screen.connect(str(path))
                self.assertEqual(screen.recv(2049,socket.MSG_WAITALL)[0],40)
                screen.sendall(b"R")
                yield ready

        def exercise(web, **kwargs):
            client = web.test_client()
            self.assertIn(b'id="shutdown"',client.get("/").data)
            login = client.post("/api/login",json={"password":"0123"},headers=ORIGIN)
            headers = dict(ORIGIN, **{"X-CSRF":login.json["token"]})
            def state():
                return client.get("/api/state").json
            wait(lambda:len(state()["clickers"]["connected"])==2)
            blue.write(edge(1)+edge(0))
            wait(lambda:state()["revision"]==2)
            orange.write(edge(1)+edge(0))
            wait(lambda:state()["revision"]==3)
            self.assertEqual(state()["match"]["labels"],["15","15"])
            data = dict(confirm=True,revision=3,match_id=state()["match_id"])
            reply = client.post("/api/shutdown",json=data,headers=headers)
            self.assertEqual(reply.json["shutdown"],"scheduled")
            self.assertEqual(helper.recv(8,socket.MSG_WAITALL),b"SRPOWER\n")
            bye = bytes([40])+b"".join(map(bytes,reply.json["frame"]))
            self.assertIn(3,bye)
            for expected in [bye,bytes([40])+bytes(2048)]:
                for _ in range(45):
                    if screen.recv(2049,socket.MSG_WAITALL)==expected:
                        break
                else:
                    self.fail("Missing shutdown frame")

        with patch("scoreboard.feed.display_feed",display), patch("signal.signal"), \
                patch("scoreboard.listener.follow",exercise), \
                patch("scoreboard.clickers.discover",lambda teams: [(v,k,None) for k,v in teams.items()]), \
                patch("scoreboard.clickers.connect",lambda path,ident:pipes.pop(ident)):
            board.serve(app.detach(),path,folder)
        restored = Owner(db)
        self.addCleanup(restored.db.close)
        self.assertEqual(restored.read()["match"].points,(1,1))
        self.assertTrue(restored.read()["undo"])
        self.assertFalse(restored.read()["shutdown"])

    def test_supervisor(self):
        code = Path("deploy/poweroff.py").read_bytes()
        self.assertEqual(hashlib.sha256(code).hexdigest(),board.HELPER)
        compile(code.decode()+board.SUPERVISOR,"helper","exec")
        self.assertNotIn("RuntimeMaxSec",board.SUPERVISOR)
        self.assertIn("helper.settimeout(None)",board.SUPERVISOR)
        self.assertIn("extra_groups=[input_gid]",board.SUPERVISOR)
