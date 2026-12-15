import unittest

from research.episode import episode, motif
from research.fugue import exchange, opening_pair, subject
from research.transition_sweep import generate


class EpisodeTest(unittest.TestCase):
    def test_trade_fragment(self):
        f = subject(42)
        x = exchange(f)
        self.assertEqual(motif(f), 4)
        fragment = f.rhythms[4:6]
        d = episode(f, x)
        self.assertEqual(d.rhythms[1][:2], fragment)
        self.assertEqual(d.rhythms[0][2:4], fragment)
        self.assertEqual(d.path.chords, (2, 2, 7, 66, 7))
        self.assertEqual(f.rng.state, 651000165)
        _, lines, _ = opening_pair(42, include_episode=True)
        for i, row in enumerate(lines):
            self.assertEqual(len(row), 22 * f.width + 1)
            self.assertEqual(row[-len(d.grid[i]) :], tuple(d.grid[i]))

    def test_temporary_anchor_on_a_tie(self):
        r = generate(4051)
        self.assertEqual(r["lines"][0][6:9], (-1, 43, 46))
        self.assertEqual(r["state"], 1672582496)

    def test_delays_and_relaxation(self):
        for seed, count, state in (
            (499, 1, 3332983993),
            (587, 1, 3330168339),
            (113, 2, 3908309412),
        ):
            with self.subTest(seed=seed):
                r = generate(seed)
                self.assertEqual(r["state"], state)
                self.assertEqual(r["relaxed"], count)
                if seed != 113:
                    self.assertEqual(r["rhythms"][1][0], 14)

    def test_other_route(self):
        with self.assertRaisesRegex(ValueError, "Voice 0"):
            f = subject(0)
            episode(f, exchange(f))

    def test_link_back_to_tonic(self):
        for seed, state, first in (
            (1846, 4074559666, 57),
            (2583, 1107661670, 56),
            (3506, 739734860, 48),
        ):
            with self.subTest(seed=seed):
                result = generate(seed)
                self.assertEqual(result["route"], "link")
                self.assertEqual(result["lines"][0][0], first)
                self.assertEqual(result["state"], state)
                self.assertEqual(len(result["keys"]), 3)

    def test_paired_variations(self):
        for seed, state in ((1, 1396683275), (215, 3182598466), (45, 286977462)):
            with self.subTest(seed=seed):
                result = generate(seed)
                self.assertEqual(result["route"], "variations")
                self.assertEqual(result["state"], state)
                self.assertEqual(result["marks"][0], 36)
        self.assertEqual(generate(215)["rhythms"][1][-2], 0)
