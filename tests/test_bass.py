import unittest

from partita import midi
from research.bass import assemble, trio
from research.bass_sweep import generate
from research.fugue import exchange, subject
from research.opening import render


class BassTest(unittest.TestCase):
    def test_three_voices(self):
        f = subject(42)
        x = exchange(f)
        t, d = trio(f, x)
        rows = assemble(f, x, t, d)
        self.assertEqual(d.before, 651000165)
        self.assertEqual(d.middle, 3021266021)
        self.assertEqual(f.rng.state, 1773601742)
        self.assertEqual({len(r) for r in rows}, {121})
        self.assertEqual(rows[3][:90], (0,) * 90)
        self.assertEqual(rows[3][90], 31)
        self.assertFalse(d.strict)
        music = render(f, dict(enumerate(rows)))
        self.assertEqual({n.voice for n in music.notes}, {0, 1, 3})
        self.assertTrue(midi.encode(music, 90, [6] * 4).startswith(b"MThd"))

    def test_other_routes(self):
        for seed, start, state in (
            (0, 20, 4258731485),
            (1, 18, 3565430967),
            (2118, 12, 4254556855),
            (1170, 18, 3124489935),
            (1528, 20, 2741000119),
        ):
            with self.subTest(seed=seed):
                r = generate(seed)
                self.assertEqual(r["start"], start)
                self.assertEqual(r["state"], state)
                for row in r["opening"]:
                    self.assertEqual(len(row), 1 + (start + r["span"]) * r["width"])

    def test_repeated_inflection(self):
        r = generate(844)
        self.assertEqual(r["opening"][1][14], 41)
        self.assertEqual(r["middle"], 2541061941)
        self.assertEqual(r["state"], 3890360459)
        self.assertEqual(r["variation"][3][14], 18)

    def test_in_place_analysis(self):
        r = generate(457)
        self.assertEqual(r["opening"][0][33:36:2], (52, 53))
        r = generate(113)
        self.assertEqual(r["opening"][1][17], -1)
        self.assertEqual(r["lines"][3][17], -1)
        self.assertEqual(r["rhythms"][3][4], 1 << r["width"])
