import shutil
import socket
import subprocess
import tempfile
import unittest
from pathlib import Path

from werkzeug.security import generate_password_hash
from scoreboard.feed import display_feed, packet
from scoreboard.owner import Owner, initialize
from scoreboard.web import create_app
from tests.test_app import event, PASSWORD, ORIGIN


class NativeTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        db = self.base / "score.sqlite"
        initialize(db, generate_password_hash(PASSWORD), brightness=40)
        self.owner = Owner(db)
        self.addCleanup(self.owner.db.close)

    def test_native_web_and_socket(self):
        app = create_app(self.owner, panel_mode=True, native=True)
        client = app.test_client()
        self.assertIn(b'max="40"', client.get("/").data)
        token = client.post("/api/login", json={"password":PASSWORD}, headers=ORIGIN).json["token"]
        headers = dict(ORIGIN, **{"X-CSRF":token})
        def send(action, **data):
            return client.post("/api/"+action, json=event(self.owner, **data), headers=headers)

        self.assertEqual(send("brightness", brightness=41).status_code,400)
        path = self.base/"test.sock"
        with display_feed(path,self.owner,native=True) as ready, socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(2)
            sock.connect(str(path))
            self.assertEqual(sock.recv(2049,socket.MSG_WAITALL), packet(self.owner.read(),40))
            self.assertFalse(ready.is_set())
            sock.sendall(b"R")
            self.assertTrue(ready.wait(1))
            for action, args in [("match/new",dict(confirm=True,first_server=0)),
                                 ("point",dict(team=0)),("undo",{}),("brightness",dict(brightness=35))]:
                response=send(action,**args)
                self.assertEqual(response.status_code,200)
                expected=bytes([response.json["brightness"]])+b"".join(map(bytes,response.json["frame"]))
                for _ in range(10):
                    if sock.recv(2049,socket.MSG_WAITALL)==expected:
                        break
                else:
                    self.fail("Panel did not follow browser")
        self.assertFalse(path.exists())

    @unittest.skipUnless(shutil.which("c++"),"requires C++ compiler")
    def test_native_decoder(self):
        exe=self.base/"check"
        subprocess.run(["c++","-std=c++17","-DFRAME_TEST","deploy/padel-native.cc","-o",str(exe)],check=True)
        def decode(data):
            return subprocess.run([str(exe),"--check"],input=data,capture_output=True)
        payload=bytes(range(4))*512
        self.assertEqual(decode(bytes([40])+payload).stdout, bytes([0,0,0,34,255,138,255,28,135,255,255,255])*512)
        for data in (bytes([0])+payload,bytes([41])+payload,bytes([40])+payload[:-1],bytes([40,4])+payload[1:]):
            self.assertNotEqual(decode(data).returncode,0)
