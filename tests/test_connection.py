import json
import unittest
from pathlib import Path

from research.connection import player_late
from research.development_sweep import generate
from research.performance import fingerprint, opening


class ConnectionTest(unittest.TestCase):
    def test_tonic_skips_the_search(self):
        r = generate(0, connection=True)
        self.assertEqual(r["route"], "direct")
        self.assertEqual(r["span"], 0)
        self.assertEqual(r["trials"], ())
        self.assertEqual(r["state"], r["before"])
        self.assertEqual(r["opening"], generate(0)["opening"])

    def test_connections(self):
        for seed, route, span, state in (
            (42, "alternating", 6, 2362693853),
            (2, "exchange", 8, 198237824),
            (85, "relay", 6, 643395224),
            (1531, "exchange", 10, 1934481478),
            (1855, "exchange", 8, 2765211552),
        ):
            with self.subTest(seed=seed):
                r = generate(seed, connection=True)
                self.assertEqual((r["route"], r["span"], r["state"]), (route, span, state))
                if seed == 42:
                    self.assertEqual(r["sources"], (7, 7))
                    self.assertEqual(r["scores"], (5, 5, 5))

    def test_no_candidate_restores_an_earlier_draft(self):
        for seed, count, state in ((162, 7, 3426666076), (905, 1, 1087806767)):
            with self.subTest(seed=seed):
                r = generate(seed, connection=True)
                self.assertEqual(len(r["trials"]), count)
                self.assertEqual(r["state"], state)
                self.assertEqual(r["chords"], generate(seed)["chords"])

    def test_delayed_first_attack_and_missing_degree(self):
        r = generate(1036, connection=True, playback=True)
        self.assertEqual(r["trials"][0][4][:2], (-1, 42))
        self.assertEqual(r["state"], 3756327380)
        r = generate(3469, connection=True, playback=True)
        self.assertEqual(r["chords"][:3], (34, 3, 3))
        self.assertEqual(r["state"], 2812782764)

    def test_position_is_strict_and_idle_is_exempt(self):
        self.assertFalse(player_late(72, 36, 3))
        self.assertTrue(player_late(73, 36, 3))
        self.assertFalse(player_late(48, 36, 3, long_lead=True))
        self.assertTrue(player_late(49, 36, 3, long_lead=True))
        self.assertFalse(player_late(-1, 6, 4))

    def test_observed_concert_scores(self):
        path = Path(__file__).resolve().parents[1] / "research/opera-openings.json"
        for case in json.loads(path.read_text()):
            with self.subTest(seed=case["seed"]):
                c = case["connection"]
                late = c["example_late_at"]
                q = opening(case["seed"], case["home"], connection=True, late_at=late)
                self.assertEqual(q.route, c["route"])
                self.assertEqual(fingerprint([r[:-1] for r in q.opening]), c["sha256"])
                if late:
                    full = opening(case["seed"], case["home"], connection=True)
                    self.assertNotEqual(full.scores, q.scores)
                    # Scan across voices before moving to the next tick.
                    first = next(
                        i
                        for i, (before, after) in enumerate(
                            zip(zip(*full.opening), zip(*q.opening), strict=True)
                        )
                        if before != after
                    )
                    self.assertEqual(first, {21251: 161, 28613: 109}[case["seed"]])

    def test_no_cutoff_before_eight_paths(self):
        early = opening(28613, 8, connection=True, late_at=1)
        eighth = opening(28613, 8, connection=True, late_at=8)
        self.assertEqual(early.scores, (23, 23, 14))
        self.assertEqual(early.opening, eighth.opening)
