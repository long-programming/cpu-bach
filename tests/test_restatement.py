import unittest

from research.bass import trio
from research.fugue import exchange, subject
from research.restatement import resume_subject, transpose
from research.restatement_sweep import generate
from research.sequence import modulate


class RestatementTest(unittest.TestCase):
    def test_subject_in_b_minor(self):
        r = generate(42)
        self.assertEqual((r["start"], r["span"]), (44, 8))
        self.assertEqual((r["before"], r["state"]), (1669304885, 1821805076))
        self.assertEqual(r["keys"], (43,) * 9)
        self.assertEqual(r["opening"][0][-9:], (42, -1, 43, -1, 46, -1, 42, -1, 47))
        self.assertEqual([row[-1] for row in r["opening"]], [47, 38, 0, 23])
        self.assertEqual({len(row) for row in r["opening"]}, {209})
        self.assertEqual([t[1] for t in r["trials"]], [1, 7, 3])
        self.assertFalse(r["strict"])
        self.assertTrue(r["filled"])

    def test_rechecking_the_earlier_accompaniment(self):
        f = subject(110)
        x = exchange(f)
        t, d = trio(f, x)
        q = modulate(f, x, t, d)
        r = resume_subject(f, x, t, d, q)
        self.assertEqual(q.opening[1][34:39:4], (47, 44))
        self.assertEqual(r.opening[1][34:39:4], (46, 45))

    def test_rhythm_and_tie_at_shared_boundaries(self):
        r = generate(620)
        self.assertEqual(r["rhythms"][1][6], 5)
        self.assertEqual(r["state"], 934619474)
        self.assertEqual(generate(1274)["marks"][:2], (44, 8))

    def test_cadence_changes_transferred_chord(self):
        r = generate(946)
        self.assertEqual(r["transferred"][0][-1], 41)
        self.assertEqual(r["chords"][-1], 0)
        self.assertEqual(r["state"], 4011861985)
        self.assertEqual([t[1] for t in r["trials"]], [1, 7, 3, 2])

    def test_strict_winner_survives_later_relaxed_trial(self):
        r = generate(422)
        self.assertTrue(r["strict"])
        self.assertEqual([t[1] for t in r["trials"]], [1, 7, 7, 7, 3])
        self.assertEqual(r["state"], 17009050)

    def test_change_of_mode(self):
        self.assertEqual(transpose(7, 7, 43), 43)
        self.assertEqual(transpose(36, 7, 43), 7)
        self.assertEqual(transpose(7, 43, 7), 36)
        self.assertEqual(transpose(70, 43, 7), 66)
