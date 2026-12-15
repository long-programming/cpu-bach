import json
import unittest
from pathlib import Path

from research.development_sweep import generate
from research.performance import fingerprint, opening


class MiddleEntryTest(unittest.TestCase):
    def test_lengths_and_cadence(self):
        for seed, start, span, state in (
            (42, 70, 8, 4175518856),
            (1, 48, 6, 3838642145),
            (141, 36, 4, 1525846417),
        ):
            with self.subTest(seed=seed):
                r = generate(seed, middle=True)
                self.assertEqual((r["start"], r["span"], r["state"]), (start, span, state))
                self.assertEqual([trial[:2] for trial in r["trials"]], [(3, span)])
                self.assertEqual(r["marks"][0], 37)

    def test_minor_subject_can_outvote_bass(self):
        r = generate(101, middle=True)
        self.assertEqual(r["marks"][0], 5)
        self.assertEqual(r["opening"][1][189:191], (35, 37))
        self.assertEqual(r["opening"][3][188], 23)

    def test_discarded_patterns_can_still_sound(self):
        for seed, mask, state in (
            (141, (1, 1, 1, 9, 1), 1525846417),
            (162, (1, 13, 5, 1, 1), 2755553739),
            (293, (1, 9, 1, 0, 0), 3311038019),
        ):
            with self.subTest(seed=seed):
                r = generate(seed, middle=True)
                self.assertEqual(r["rhythms"][0], mask)
                self.assertEqual(r["state"], state)
                self.assertTrue(
                    any(n > 0 for n in r["opening"][0][(r["start"] + 1) * r["width"] :])
                )

    def test_relay_leap_survives_the_boundary(self):
        r = generate(1, middle=True, playback=True)
        self.assertEqual(r["opening"][0][192:196], (45, 48, -1, -1))
        self.assertEqual(r["opening"][3][192:200], (21, -1, -1, -1, 24, -1, -1, -1))
        self.assertEqual(r["state"], 902204316)

    def test_opera_frames(self):
        path = Path(__file__).resolve().parents[1] / "research/opera-openings.json"
        for case in json.loads(path.read_text()):
            with self.subTest(seed=case["seed"]):
                point = case["middle"]
                entry = opening(
                    case["seed"],
                    case["home"],
                    middle=True,
                    late_at=case["connection"]["example_late_at"],
                )
                self.assertEqual(entry.part.offset + entry.part.span, point["units"])
                self.assertEqual(fingerprint([r[:-1] for r in entry.opening]), point["sha256"])
                self.assertEqual([r[-1] for r in entry.opening[1:]], point["boundary"][1:])
