import unittest

from scoreboard.engine import Match, point
from scoreboard.summary import trial_summary


class SummaryTests(unittest.TestCase):
    def test_idle_finished_and_restarted(self):
        def summary(match):
            return trial_summary(dict(revision=72, match=match))

        self.assertIn("idle", summary(None))
        for team, name in enumerate(("Blue", "Orange")):
            match = Match(first_server=0, best_of=1)
            for _ in range(24):
                match = point(match, team)
            self.assertIsNone(match.server)
            self.assertIn("winner " + name, summary(match))
            self.assertIn("0-6" if team else "6-0", summary(match))
            self.assertNotIn("serving", summary(match))
            fresh = Match(first_server=team)
            self.assertIn("serving " + name, summary(fresh))
            self.assertIn("score 0-0", summary(fresh))

    def test_finished_best_of_three(self):
        match = Match(first_server=1, sets=((6, 4), (3, 6), (8, 7)))
        self.assertEqual(trial_summary(dict(revision=72, match=match)),
                         "Trial revision 72 winner Blue, sets (Blue-Orange) 6-4, 3-6, 8-7")
