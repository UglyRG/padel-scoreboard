import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from scoreboard.clickers import Button, clicker_input, discover, EVENT, mapping
from scoreboard.display import Canvas, state_frame, render
from scoreboard.owner import Owner, initialize
from scoreboard.web import create_app
from tests.test_app import event, ORIGIN

BLUE = "02:00:00:00:00:AA"
ORANGE = "02:00:00:00:00:BB"


def wait(condition):
    end = time.monotonic() + 3
    while not condition():
        if time.monotonic() >= end:
            raise AssertionError("Reader timed out")
        time.sleep(.01)


def edge(value, stamp=None, code=115, kind=1):
    stamp = time.monotonic() if stamp is None else stamp
    return EVENT.pack(int(stamp), int((stamp % 1)*1e6), kind, code, value)


class ClickerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.config = self.root / "clickers.json"
        self.config.write_text(json.dumps({"Blue": BLUE.lower(), "Orange": ORANGE}))
        self.config.chmod(0o600)
        db = self.root / "game.sqlite"
        initialize(db, "fixture")
        self.owner = Owner(db)
        self.addCleanup(self.owner.db.close)

    def start(self):
        self.owner.submit("match/new", event(self.owner, confirm=True, first_server=0))

    def test_select_only_verified_devices(self):
        teams = mapping(self.config)
        for i, (bus, name) in enumerate([("0003",BLUE), ("0005","unknown"),
                                         ("0005",ORANGE), ("0005",BLUE.lower())]):
            d = self.root / f"event{i}" / "device"
            (d / "id").mkdir(parents=True)
            (d / "id/bustype").write_text(bus)
            (d / "uniq").write_text(name)
        self.assertEqual({path.name:t for t,_,path in discover(teams,self.root)},
                         {"event2":1,"event3":0})
        self.config.chmod(0o644)
        with self.assertRaises(ValueError):
            mapping(self.config)
        self.config.chmod(0o600)
        self.config.write_text(json.dumps({"Blue":BLUE,"Orange":BLUE.lower()}))
        with self.assertRaises(ValueError):
            mapping(self.config)

    def test_edges(self):
        button = Button()
        self.assertIsNone(button.edge(30, 1, 0))
        values = [(0,1),(.01,1),(.02,2),(.03,0),(.04,1),(.05,0),(.24,1),(2,2),(3,0)]
        self.assertEqual([g for stamp,v in values if (g := button.edge(115,v,stamp))],
                         [(0,False),(.24,True)])

    def test_release_threshold_and_disconnect(self):
        for duration, undo in [(1.499999,False), (1.5,True), (12,True)]:
            button = Button()
            self.assertIsNone(button.edge(115,1,123.4))
            self.assertIsNone(button.edge(115,2,124))
            self.assertEqual(button.edge(115,0,123.4+duration),(123.4,undo))
            self.assertIsNone(button.edge(115,0,150))
        button.edge(115,1,160)
        self.assertIsNone(Button().edge(115,0,163))

    def test_own_last_point_only_and_preview(self):
        self.start()
        def hold(team):
            return self.owner.click(team,time.monotonic(),undo=True)
        self.assertIsNone(hold(0))
        self.owner.click(0,time.monotonic())
        before = time.monotonic()
        self.owner.submit("point",event(self.owner,team=0))
        self.assertIsNone(self.owner.click(0,before,undo=True))
        self.owner.click(1,time.monotonic())
        self.assertIsNone(hold(0))
        self.assertEqual(hold(1),5)
        self.assertEqual(self.owner.read()["match"].points,(2,0))
        state = self.owner.read()
        expected = Canvas()
        expected.text("UNDO",32,9,3,3)
        self.assertEqual(state_frame(state),expected.frame())
        self.assertEqual(state_frame(dict(state,elapsed=1.2)),render(state["match"]))
        self.assertIsNone(hold(1))
        self.assertEqual(hold(0),6)
        self.assertEqual(self.owner.read()["match"].points,(1,0))

    def test_undo_winner_after_restart(self):
        self.owner.submit("match/new",event(self.owner,confirm=True,first_server=0,best_of=1))
        for _ in range(24):
            self.owner.click(1,time.monotonic())
        self.assertEqual(self.owner.read()["match"].winner,1)
        self.owner.db.close()
        self.owner = Owner(self.root / "game.sqlite")
        self.addCleanup(self.owner.db.close)
        self.assertIsNone(self.owner.click(0,time.monotonic(),undo=True))
        self.assertEqual(self.owner.click(1,time.monotonic(),undo=True),26)
        m = self.owner.read()["match"]
        self.assertEqual((m.games,m.points,m.server),((0,5),(0,3),1))

    def test_match_boundary_and_lock(self):
        self.assertIsNone(self.owner.click(0,time.monotonic()))
        self.start()
        old = time.monotonic()
        self.start()
        self.assertIsNone(self.owner.click(1,old))
        self.assertEqual(self.owner.click(0,time.monotonic()),3)
        self.owner.request_shutdown(event(self.owner), lambda:"simulation")
        self.assertIsNone(self.owner.click(1,time.monotonic()))

    def test_synthetic_fifty_presses_each(self):
        self.start()
        buttons = [Button(), Button()]
        for i in range(50):
            for team, button in enumerate(buttons):
                stamp = self.owner.match_started + i * .3
                self.assertIsNone(button.edge(115, 1, stamp))
                self.assertIsNone(button.edge(115, 2, stamp+.01))
                start,undo = button.edge(115, 0, stamp+.2)
                self.assertEqual(self.owner.click(team,start,undo=undo), 2 + i*2 + team)
        self.assertEqual(self.owner.read()["match"].labels, ("40","40"))

    def test_both_teams_reconnect_undo_and_overflow(self):
        self.start()
        pipes = {}
        def connect(path, identity):
            if identity not in pipes:
                raise OSError
            return pipes.pop(identity)
        def attach(identity):
            fd, writer = os.pipe()
            pipes[identity] = fd
            return os.fdopen(writer, "wb", buffering=0)
        def devices(teams):
            return [(t,k,None) for k,t in teams.items()]
        with patch("scoreboard.clickers.discover", devices), patch("scoreboard.clickers.connect",connect), \
                attach(BLUE) as blue, attach(ORANGE) as orange, \
                clicker_input(self.owner,self.config) as status:
            wait(lambda:len(status()["connected"])==2)
            web = create_app(self.owner,clickers=status).test_client()
            self.assertNotIn("clickers",web.get("/api/state").json)
            with web.session_transaction() as session:
                session["token"] = "fixture"
            info = web.get("/api/state").json
            self.assertEqual(sorted(info["clickers"]["connected"]),[0,1])
            self.assertNotIn(BLUE,json.dumps(info))
            blue.write(edge(1)+edge(2)+edge(1)+edge(0)+edge(1)+edge(0))
            orange.write(edge(1)+edge(0))
            wait(lambda:self.owner.read()["revision"]==3)
            self.assertEqual(self.owner.read()["match"].points,(1,1))
            blue.close()
            orange.close()
            wait(lambda:not status()["connected"])
            with attach(ORANGE) as right:
                wait(lambda:status()["connected"]==(1,))
                with attach(BLUE):
                    wait(lambda:status()["connected"]==(1,0))
                    right.write(edge(1)+edge(0))
                    wait(lambda:self.owner.read()["revision"]==4)
                    self.assertEqual(web.get("/api/state").json["match"]["labels"],["15","30"])
                    undo=web.post("/api/undo",headers={**ORIGIN,"X-CSRF":"fixture"},json=event(self.owner))
                    self.assertEqual(undo.json["match"]["labels"],["15","15"])
                    right.write(edge(1)+edge(0,code=3,kind=0))
                    wait(lambda:status()["warning"])
                    self.assertEqual(self.owner.read()["revision"],5)

    def test_delayed_remote_and_disconnect_during_hold(self):
        self.start()
        available = {}

        def attach():
            fd, writer = os.pipe()
            available[BLUE] = fd
            return self.enterContext(os.fdopen(writer, "wb", buffering=0))

        def discover_blue(teams):
            if BLUE in available:
                yield teams[BLUE], BLUE, None

        with patch("scoreboard.clickers.discover", discover_blue), \
                patch("scoreboard.clickers.connect", lambda path, key: available.pop(key)), \
                clicker_input(self.owner, self.config) as status:
            self.assertFalse(status()["connected"])
            self.owner.submit("point", event(self.owner, team=1))
            first = attach()
            wait(lambda: status()["connected"] == (0,))
            first.write(edge(1))
            first.close()
            wait(lambda: not status()["connected"])
            second = attach()
            wait(lambda: status()["connected"] == (0,))
            second.write(edge(0) + edge(1) + edge(0))
            wait(lambda: self.owner.read()["revision"] == 3)
            self.assertEqual(self.owner.read()["match"].points, (1, 1))
            self.assertFalse(status()["warning"])
