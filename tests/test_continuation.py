import json
import unittest
from pathlib import Path

from research.development_sweep import generate
from research.performance import fingerprint, opening


class ContinuationTest(unittest.TestCase):
    def test_all_routes(self):
        for seed, route, span, state in (
            (42, "chain", 6, 1268693417),
            (33, "free", 6, 3909275799),
            (162, "exchange", 8, 2414576277),
            (421, "dominants", 12, 953954461),
            (854, "relay", 6, 3295184878),
            (1513, "fifths", 8, 3818747507),
        ):
            with self.subTest(seed=seed):
                r = generate(seed, continuation=True)
                self.assertEqual((r["route"], r["span"], r["state"]), (route, span, state))
                if seed == 33:
                    self.assertTrue(r["abandoned"])
                    self.assertEqual(r["scores"], (11, 11, 11))
                if seed == 421:
                    self.assertEqual(r["scores"], (-192, -256, -192))

    def test_original_rest_at_midpoint(self):
        r = generate(400, continuation=True)
        self.assertEqual((r["route"], r["span"], r["state"]), ("chain", 12, 2180652220))

    def test_harmony_from_the_abandoned_chain(self):
        for seed, chords, state in ((192, (7, 36, 0), 2229226258), (388, (0, 41, 5), 1464275030)):
            with self.subTest(seed=seed):
                r = generate(seed, continuation=True, playback=True)
                self.assertEqual(r["chords"][:3], chords)
                self.assertEqual(r["state"], state)

    def test_pitches_before_the_middle_entry_ended(self):
        r = generate(2993, continuation=True, playback=True)
        self.assertEqual(r["route"], "fifths")
        self.assertEqual(r["trials"][0], (0, 2, 3918883494, False, (48, 0, 0, 0, 0, 0, 57)))
        self.assertEqual(r["state"], 2920798980)

    def test_next_opera_frames(self):
        path = Path(__file__).resolve().parents[1] / "research/opera-openings.json"
        for case in json.loads(path.read_text()):
            if "continuation" not in case:
                continue
            with self.subTest(seed=case["seed"]):
                point = case["continuation"]
                r = opening(
                    case["seed"],
                    case["home"],
                    continuation=True,
                    late_at=case["connection"]["example_late_at"],
                    episode_late_at=point["example_late_at"],
                )
                self.assertEqual(r.part.offset + r.part.span, point["units"])
                self.assertEqual([row[-1] for row in r.opening], point["boundary"])
                self.assertEqual(fingerprint([row[:-1] for row in r.opening]), point["sha256"])

    def test_cutoff_during_second_episode(self):
        full = opening(14187, 2, continuation=True)
        live = opening(14187, 2, continuation=True, episode_late_at=326)
        self.assertEqual(full.scores, (135, 134, 134))
        self.assertEqual(live.scores, (73, 74, 75))
        diff = [
            i
            for x, y in zip(full.opening, live.opening, strict=True)
            for i, (a, b) in enumerate(zip(x, y, strict=True))
            if a != b
        ]
        self.assertEqual((min(diff), len(diff)), (226, 15))
