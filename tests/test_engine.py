import unittest
from dataclasses import replace
from scoreboard.engine import Match, point, restore_point, change_threshold
from scoreboard.display import render


def play(m, sequence):
    for team in sequence:
        m = point(m, int(team))
    return m


def games(m, sequence):
    for team in sequence:
        m = play(m, team*4)
    return m


class Rules(unittest.TestCase):
    def test_deuce(self):
        m = Match(0)
        for label in ("0", "15", "30", "40"):
            self.assertEqual(m.labels[0], label)
            if label != "40":
                m = point(m, 0)
        m = play(m, "111")
        self.assertEqual(play(m, "0110"*20), m)
        self.assertEqual(point(m, 0).labels, ("AD", "40"))
        self.assertEqual(play(m, "11").games, (0, 1))
        self.assertEqual(point(replace(m, golden=True), 0).games, (1, 0))

    def test_sets(self):
        for n in (4, 5, 6):
            m = games(Match(1), "01"*n + "00")
            self.assertEqual(m.sets, ((n+2, n),))
            self.assertEqual(m.server, 1)
        self.assertEqual(games(Match(0), "0").server, 1)
        for sequence in ("00", "11", "010", "101"):
            m = games(Match(1), "".join(i*6 for i in sequence))
            self.assertEqual(m.winner, int(sequence[-1]))
            with self.assertRaises(ValueError):
                point(m, 1)

    def test_break(self):
        for first in (0, 1):
            for at in (6, 7):
                m = games(Match(first, default_at=at, golden=True), "01"*at)
                self.assertTrue(m.tiebreak)
                self.assertEqual([play(m, "0"*n).server for n in range(6)],
                                 [first, 1-first, 1-first, first, first, 1-first])
                for seq in ("0"*7, "10"*10+"00"):
                    end = play(m, seq)
                    self.assertEqual(end.sets, ((at+1, at),))
                    self.assertEqual(end.server, 1-first)

    def test_override(self):
        m = games(Match(0), "01"*6)
        self.assertFalse(m.tiebreak)
        self.assertEqual(change_threshold(point(Match(1), 0), 6).points, (1, 0))
        short = change_threshold(m, 6)
        self.assertTrue(short.tiebreak)
        self.assertFalse(change_threshold(short, 7).tiebreak)
        for state, at in [(point(m, 0), 6), (point(short, 0), 7), (games(m, "0"), 6)]:
            with self.assertRaises(ValueError):
                change_threshold(state, at)
        end = play(short, "1"*7)
        self.assertEqual(end.at, 7)
        self.assertEqual(restore_point(end, play(short, "1"*6)).at, 6)

    def test_undo(self):
        m = Match(1, best_of=1)
        history = []
        for team in "00001111"*7 + "1"*7:
            history.append(m)
            m = point(m, int(team))
        self.assertEqual(m.winner, 1)
        for previous in reversed(history):
            m = restore_point(m, previous)
            self.assertEqual(m, previous)

    def test_pixels(self):
        m = Match(0)
        ad = play(m, "0101010")
        tb = games(m, "01"*7)
        extended = play(tb, "01"*10)
        self.assertEqual(extended.labels, ("10", "10"))
        for state in (m, ad, extended):
            frame = render(state)
            self.assertEqual(len(frame), 32)
            self.assertTrue(all(len(row) == 64 for row in frame))
            self.assertEqual(set(b"".join(frame)), {0, 1, 2, 3})
            self.assertEqual(frame[state.server*16+6][1], 3)
        self.assertNotEqual(render(ad), render(extended))
        for seq in ("0", "000000"):
            state = games(m, seq)
            self.assertNotEqual(render(state, 0, m), render(state, 2, m))
        final = games(Match(0, 1), "111111")
        self.assertEqual(render(final), render(final, 90))
        self.assertNotIn(1, b"".join(render(final)))
