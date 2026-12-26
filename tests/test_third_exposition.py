import json
import unittest
from pathlib import Path

from research.development_sweep import generate
from research.performance import compose_through, fingerprint


class ThirdExpositionTest(unittest.TestCase):
    def test_longer_subject_skips_without_drawing(self):
        for seed in (0, 1):
            r = generate(seed, third_exposition=True)
            self.assertEqual((r["span"], r["route"], r["trials"]), (0, "skip", ()))
            self.assertEqual(r["state"], r["before"])

    def test_inverted_entry_and_answer_routes(self):
        for seed, route, n, trials, state in (
            (3, "inverted middle / retry / exchange", 18, 27, 2266048184),
            (4, "inverted upper / retry / link", 16, 28, 728805076),
            (11, "inverted upper / direct / variations", 16, 22, 1765156378),
            (271, "inverted middle / direct / exchange", 16, 26, 1631234062),
        ):
            r = generate(seed, third_exposition=True)
            self.assertEqual(
                (r["route"], r["span"], len(r["trials"]), r["state"]), (route, n, trials, state)
            )

    def test_countertheme_boundary(self):
        r = generate(1786, third_exposition=True)
        self.assertEqual(r["rhythms"][1][8], 5)
        self.assertEqual(r["state"], 3304823194)
        r = generate(525, third_exposition=True)
        self.assertEqual(r["rhythms"][1][6], 5)
        self.assertEqual(r["state"], 961195568)

    def test_upper_countertheme_boundary(self):
        for seed, playback in ((2913, False), (3600, True)):
            r = generate(seed, playback=playback, third_exposition=True)
            self.assertEqual(r["rhythms"][0][8], 15)

    def test_negative_transposition(self):
        r = generate(83, third_exposition=True)
        self.assertEqual(r["trials"][10][4][0], 38)
        self.assertEqual(r["state"], 1291549058)

    def test_inverted_subject_drops_seventeen_semitones(self):
        r = generate(973, third_exposition=True, playback=True)
        self.assertEqual(r["trials"][11][2], 2033306076)
        self.assertEqual(r["state"], 912544850)

    def test_incomplete_inversion(self):
        r = generate(2046, third_exposition=True)
        self.assertEqual(r["trials"][10][4][0], 47)
        self.assertEqual(r["state"], 419381598)

    def test_strings_live_at_unit_114(self):
        path = Path(__file__).resolve().parents[1] / "research" / "opera-third-expositions.json"
        (case,) = json.loads(path.read_text())
        r = compose_through(
            case["seed"],
            case["home"],
            "third_exposition",
            playback=True,
            instrument=case["instrument"],
        )
        self.assertEqual(fingerprint(r.last.opening), case["sha256"])
        self.assertEqual(r.subject.rng.state, case["frame_state"])
        self.assertEqual(r.last.opening[0][333:], (0,) * 10)

    def test_partner_harmony_before_subject_replacement(self):
        r = generate(2473, third_exposition=True, playback=True)
        self.assertEqual(r["trials"][18][2], 2007966507)
        self.assertEqual(r["state"], 3567194921)
