import tempfile
import unittest
from ipaddress import IPv4Interface
from pathlib import Path
from unittest.mock import patch

from deploy import network as net
from scoreboard.listener import address

HOME = "synthetic-home"
IP = IPv4Interface("192.168.1.7/24")


class NetworkTests(unittest.TestCase):
    def setUp(self):
        self.run = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.selector = net.Selector(HOME, 30, self.run)
        self.lease = self.run / "listen"
        self.clock = self.enterContext(patch("time.monotonic", return_value=100))
        self.observe = self.enterContext(patch.object(net, "observe", return_value=(None, None)))
        self.up = self.enterContext(patch.object(net, "activate"))
        self.forward = self.enterContext(patch.object(net, "check_forwarding"))
        self.radio = self.enterContext(patch.object(net, "check_radio"))
        self.dhcp = self.enterContext(patch.object(net, "dhcp"))

    def test_home_lease_just_before_deadline_needs_no_internet_probe(self):
        self.observe.return_value = HOME, None
        self.selector.tick()
        self.clock.return_value += 29
        self.observe.return_value = HOME, IP
        with patch.object(net, "command") as command:
            self.selector.tick()
            command.assert_not_called()
        self.assertEqual((self.run / "mode").read_text(), "home")
        self.assertEqual(address(self.lease), str(IP.ip))
        self.up.assert_not_called()
        self.dhcp.assert_not_called()

    def test_untrusted_lease_then_court_restart_then_new_boot(self):
        self.observe.return_value = "other", IP
        self.selector.tick()
        self.assertFalse(self.lease.exists())
        self.clock.return_value += 30
        self.selector.tick()
        self.up.assert_called_once_with(net.AP)
        self.observe.return_value = net.AP, net.COURT
        self.selector.tick()
        self.assertEqual(address(self.lease), str(net.COURT.ip))
        self.observe.return_value = HOME, IP
        net.Selector(HOME, 30, self.run).tick()
        self.assertEqual(self.up.call_count, 2)
        self.up.assert_called_with(net.AP)
        self.assertFalse(self.lease.exists())
        fresh = self.run / "next-boot"
        fresh.mkdir()
        net.Selector(HOME, 30, fresh).tick()
        self.assertEqual(address(fresh / "listen"), str(IP.ip))
        self.assertEqual(self.up.call_count, 2)

    def test_failed_dhcp_start_retries_without_publishing(self):
        self.observe.return_value = net.AP, net.COURT
        self.dhcp.side_effect = [OSError(), None, None]
        with self.assertRaises(OSError):
            self.selector.tick()
        self.assertFalse(self.lease.exists())
        self.selector.tick()
        self.assertEqual([c.args[0] for c in self.dhcp.call_args_list],
                         ["start", "stop", "start"])
        self.assertEqual(address(self.lease), str(net.COURT.ip))

    def test_home_disconnect_and_restart_preserve_mode(self):
        self.observe.return_value = HOME, IP
        self.selector.tick()
        self.assertEqual(address(self.lease), str(IP.ip))
        self.clock.return_value += 6
        self.assertIsNone(address(self.lease))
        self.observe.return_value = None, None
        self.clock.return_value += 60
        net.Selector(HOME, 30, self.run).tick()
        self.up.assert_called_once_with(HOME)
        self.assertFalse(self.lease.exists())
        self.dhcp.assert_not_called()

    def test_prolonged_home_loss_and_new_lease(self):
        self.observe.return_value = HOME, IP
        self.selector.tick()
        self.observe.return_value = None, None
        for elapsed in (1, 5, 15, 16, 120):
            self.clock.return_value = 100 + elapsed
            self.selector.tick()
            self.assertFalse(self.lease.exists())
        self.assertEqual([call.args for call in self.up.call_args_list], [(HOME,)] * 3)
        self.observe.return_value = HOME, IPv4Interface("192.168.1.23/24")
        self.selector.tick()
        self.assertEqual(address(self.lease), "192.168.1.23")
        self.dhcp.assert_not_called()

    def test_court_does_not_publish_wrong_subnet_or_enable_forwarding(self):
        self.selector.mode = "court"
        self.observe.return_value = net.AP, IP
        self.selector.tick()
        self.dhcp.assert_not_called()
        self.assertFalse(self.lease.exists())
        self.observe.return_value = net.AP, net.COURT
        self.selector.tick()
        self.assertEqual(address(self.lease), "10.42.0.1")
        self.forward.side_effect = ValueError()
        with self.assertRaises(ValueError):
            self.selector.tick()
        self.dhcp.assert_called_with("stop")
        self.assertFalse(self.lease.exists())

    def test_deadline_and_late_home(self):
        self.observe.side_effect = ValueError()
        with self.assertRaises(ValueError):
            self.selector.tick()
        self.assertIsNone(self.selector.deadline)
        self.observe.side_effect = None
        self.observe.return_value = HOME, IPv4Interface("169.254.1.1/16")
        self.selector.tick()
        self.clock.return_value += 29
        self.selector.tick()
        self.up.assert_not_called()
        self.clock.return_value += 1
        self.selector.tick()
        self.up.assert_called_once_with(net.AP)
        self.observe.return_value = net.AP, net.COURT
        self.selector.tick()
        self.dhcp.assert_called_once_with("start")
        self.assertEqual(address(self.lease), "10.42.0.1")
        self.observe.return_value = HOME, IP
        self.clock.return_value += 20
        self.selector.tick()
        self.dhcp.assert_called_with("stop")
        self.up.assert_called_with(net.AP)
        self.assertIsNone(address(self.lease))

    def test_blocked_radio_does_not_lock_out_late_home(self):
        self.selector.tick()
        self.clock.return_value += 30
        self.radio.side_effect = ValueError()
        with self.assertRaises(ValueError):
            self.selector.tick()
        self.assertFalse((self.run / "mode").exists())
        self.up.assert_not_called()
        self.observe.return_value = HOME, IP
        self.selector.tick()
        self.assertEqual(address(self.lease), str(IP.ip))

    def test_forwarding_blocks_activation_and_dhcp(self):
        self.selector.mode = "court"
        self.forward.side_effect = ValueError()
        with self.assertRaises(ValueError):
            self.selector.tick()
        self.up.assert_not_called()
        self.dhcp.assert_not_called()

    def test_observation_loss_stops_dhcp(self):
        self.observe.return_value = net.AP, net.COURT
        self.selector.tick()
        self.observe.side_effect = ValueError()
        with self.assertRaises(ValueError):
            self.selector.tick()
        self.dhcp.assert_called_with("stop")
        self.assertIsNone(address(self.lease))

    def test_restore_even_when_observation_fails(self):
        self.observe.side_effect = ValueError()
        net.restore(HOME, self.run)
        self.up.assert_called_once_with(HOME)
        self.assertEqual((self.run / "mode").read_text(), "home")

    def test_rehearsal_does_not_cycle_home(self):
        self.observe.return_value = HOME, IP
        net.restore(HOME, self.run, rehearsal=True)
        self.up.assert_not_called()

    def test_rehearsal_cannot_request_connection_even_on_error(self):
        self.observe.side_effect = [(net.AP, net.COURT), (HOME, None), ValueError()]
        for _ in range(3):
            with self.assertRaises(RuntimeError):
                net.restore(HOME, self.run, rehearsal=True)
        self.up.assert_not_called()

    def test_invalid_leases(self):
        for value in ("100 0.0.0.0", "100 ::", "100 8.8.8.8", "101 10.42.0.1", "bad"):
            self.lease.write_text(value)
            self.assertIsNone(address(self.lease))


class ObservationTests(unittest.TestCase):
    @patch.dict("os.environ", PADEL_CHANNEL="6")
    @patch.object(net, "command")
    def test_country_and_channel_before_activation(self, command):
        reg = "global\ncountry GR: DFS-ETSI\nphy#0\ncountry 99: DFS-UNSET\n"
        line = " * 2437.0 MHz [6] (20.0 dBm)"
        for domain, freq in [(reg.replace("GR", "US"), line),
                             (reg.replace("99", "DE"), line), ("", line),
                             (reg, line + " (no IR)"), (reg, line + " (disabled)"),
                             (reg, line.replace("[6]", "[1]"))]:
            command.reset_mock()
            command.side_effect = [domain, freq]
            with self.assertRaises(ValueError):
                net.activate(net.AP)
            self.assertTrue(all(call.args[0] == "/usr/sbin/iw"
                                for call in command.call_args_list))
        command.side_effect = [reg, line, ""]
        net.activate(net.AP)
        self.assertEqual(command.call_args.args[0], "/usr/bin/nmcli")

    @patch.dict("os.environ", PADEL_CHANNEL="6")
    @patch.object(net, "command")
    @patch.object(Path, "read_text")
    def test_home_country_hint(self, boot, command):
        reg = "global\ncountry DE: DFS-ETSI\nphy#0\ncountry 99: DFS-UNSET\n"
        line = "\t\t* 2437.0 MHz [6] (20.0 dBm)"
        gr = "cfg80211.ieee80211_regdom=GR"
        boot.return_value = gr
        command.side_effect = [reg, line, ""]
        net.activate(net.AP)
        self.assertEqual(command.call_args.args[0], "/usr/bin/nmcli")
        for setting, domain, row in [
                ("", reg, line), (gr.replace("GR", "DE"), reg, line),
                (gr + " " + gr, reg, line), (gr, reg.replace("99", "DE"), line),
                (gr, reg.replace("ETSI", "UNSET"), line),
                (gr, reg, line + " (no IR)"), (gr, reg, line + " (disabled)"),
                (gr, reg, line.replace("20.0", "20.1")),
                (gr, reg, line.replace("20.0", "20..0")),
                (gr, reg, line + "\n" + line)]:
            with self.subTest(setting=setting, domain=domain, row=row):
                boot.return_value = setting
                command.reset_mock()
                command.side_effect = [domain, row]
                with self.assertRaises(ValueError):
                    net.activate(net.AP)
                self.assertTrue(all(call.args[0] == "/usr/sbin/iw"
                                    for call in command.call_args_list))
        with patch.dict("os.environ", PADEL_CHANNEL="1"):
            command.side_effect = [reg, " * 2412 MHz [1] (20 dBm)"]
            with self.assertRaises(ValueError):
                net.check_radio()

    @patch.object(net, "command")
    def test_device_output(self, command):
        command.return_value = "100 (connected)\nsynthetic-home\n192.168.1.7/24\n"
        self.assertEqual(net.observe(), (HOME, IP))
        command.return_value = "30 (disconnected)\n\n"
        self.assertEqual(net.observe(), (None, None))
        command.return_value = "20 (unavailable)\n\n"
        with self.assertRaises(ValueError):
            net.observe()


class ListenerTests(unittest.TestCase):
    def test_real_socket_reconnect(self):
        import http.client
        import json
        import socket
        import threading
        import time

        from werkzeug.security import generate_password_hash

        from scoreboard.listener import follow
        from scoreboard.owner import Owner, initialize
        from scoreboard.web import create_app

        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        db = Path(self.enterContext(tempfile.TemporaryDirectory())) / "score.sqlite"
        initialize(db, generate_password_hash("synthetic"))
        owner = Owner(db)
        self.addCleanup(owner.db.close)
        app = create_app(owner)
        stop = threading.Event()
        host = "127.0.0.1"
        authority = f"{host}:{port}"
        thread = threading.Thread(target=follow, args=(app, lambda: host, stop, port))
        thread.start()
        self.addCleanup(thread.join, 4)
        self.addCleanup(stop.set)

        def wait_for(online):
            deadline = time.monotonic() + 4
            while time.monotonic() < deadline:
                with socket.socket() as probe:
                    if (probe.connect_ex(("127.0.0.1", port)) == 0) == online:
                        return
                time.sleep(0.05)
            self.fail("Listener did not reach expected state")

        def request(path, data=None, **headers):
            client = http.client.HTTPConnection(authority, timeout=3)
            try:
                client.request("GET" if data is None else "POST", "/api/" + path,
                               None if data is None else json.dumps(data),
                               {"Origin": "http://" + authority,
                                "Content-Type": "application/json", **headers})
                response = client.getresponse()
                return response.status, response.getheader("Set-Cookie"), response.read()
            finally:
                client.close()

        wait_for(True)
        self.assertEqual(request("state", Host="localhost")[0], 400)
        self.assertEqual(request("point", {})[0], 403)
        status, cookie, body = request("login", {"password": "synthetic"})
        self.assertEqual(status, 200)
        state = json.loads(body)
        auth = {"Cookie": cookie.split(";")[0], "X-CSRF": state["token"]}
        status, _, body = request("match/new", dict(first_server=0, confirm=True,
            revision=state["revision"], match_id=state["match_id"], event_id="a"*32), **auth)
        self.assertEqual(status, 200)
        match = json.loads(body)
        host = None
        wait_for(False)
        # A local input can continue through the serialized owner with HTTP down.
        owner.submit("point", dict(team=0, revision=match["revision"],
                                   match_id=match["match_id"], event_id="b"*32))
        host = "127.0.0.1"
        wait_for(True)
        resumed = json.loads(request("state", **auth)[2])
        for key in ("match_id", "token"):
            self.assertEqual(resumed[key], match[key])
        self.assertEqual(resumed["revision"], match["revision"] + 1)
        self.assertEqual(resumed["match"]["labels"], ["15", "0"])
        status, _, body = request("undo", dict(revision=resumed["revision"],
            match_id=resumed["match_id"], event_id="c"*32), **auth)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["match"]["labels"], ["0", "0"])
        self.assertIsNone(json.loads(request("state")[2])["token"])
