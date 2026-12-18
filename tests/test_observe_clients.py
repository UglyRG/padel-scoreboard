import unittest
from unittest.mock import patch, Mock

from deploy.observe_clients import count_stations, sample


class ObserverTests(unittest.TestCase):
    def test_driver_reporting(self):
        self.assertEqual(count_stations(""), (0, 0))
        self.assertEqual(count_stations("Station synthetic\n"), (1, None))
        self.assertEqual(count_stations("Station alpha\n authorized: yes\n"
                                        "Station beta\n authorized: no\n"), (2, 1))

    @patch("deploy.observe_clients.subprocess.run")
    def test_home_skips_station_dump(self, run):
        run.return_value.stdout = " type managed\n"
        self.assertEqual(sample(), "outside AP mode")
        run.assert_called_once()

    @patch("deploy.observe_clients.os.geteuid", return_value=0)
    @patch("deploy.observe_clients.subprocess.run")
    def test_ap_reports_only_counts(self, run, uid):
        run.side_effect = [Mock(stdout=" type AP\n"), Mock(stdout="Station alpha\n")]
        self.assertEqual(sample(), "AP mode, driver stations=1, authorized=unknown")
