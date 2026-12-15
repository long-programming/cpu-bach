import json
import unittest
from pathlib import Path

from research.development_sweep import generate
from research.performance import fingerprint, opening


class CadenceTest(unittest.TestCase):
    def test_tonic_needs_no_bridge(self):
        r = generate(0, cadence=True)
        self.assertEqual((r["route"], r["span"], r["trials"]), ("skip", 0, ()))
        self.assertEqual(r["state"], r["before"])

    def test_compressed_cadence(self):
        r = generate(42, cadence=True)
        self.assertEqual((r["route"], r["start"], r["span"]), ("compressed", 84, 2))
        self.assertEqual(tuple(t[:2] for t in r["trials"]), ((3, 4), (1, 4), (0, 4)))
        self.assertEqual(r["opening"][0][-9:], (42, 49, 47, 50, 49, 55, 52, 54, 50))
        self.assertEqual(r["chords"], (7, 70, 43))
        self.assertEqual(r["state"], 2976548107)

    def test_ordinary_cadence(self):
        for s, width, state in ((3, 3, 795360962), (20, 6, 3170706131)):
            with self.subTest(seed=s):
                r = generate(s, cadence=True)
                self.assertEqual((r["route"], r["width"], r["state"]), ("ordinary", width, state))
                self.assertEqual([t[1] for t in r["trials"]], [2] * 3)

    def test_failed_bass_keeps_chord_and_key(self):
        for seed, chords, keys, state in (
            (251, (7, 41, 41), (41, 41, 41), 2012256953),
            (1110, (2, 0, 43), (43, 7, 43), 3728152233),
            (1201, (128, 0, 5), (5, 5, 5), 409378356),
            (1829, (5, 5, 34), (34, 5, 34), 4213107889),
        ):
            with self.subTest(seed=seed):
                r = generate(seed, cadence=True)
                self.assertFalse(r["trials"][0][3])
                self.assertEqual((r["chords"], r["keys"], r["state"]), (chords, keys, state))

    def test_keyboard_and_string_scoring(self):
        a = opening(52127, 3, cadence=True, instrument=1)
        b = opening(52127, 3, cadence=True, instrument=8)
        first = next(i for i, (x, y) in enumerate(zip(zip(*a.opening), zip(*b.opening))) if x != y)
        self.assertEqual(first, 43)
        self.assertEqual((a.route, b.route), ("skip", "ordinary"))
        self.assertEqual(len(a.opening[0]), 151)
        self.assertEqual(len(b.opening[0]), 175)
        self.assertEqual(b.opening[1][42:48], (43, 44, 46, 48, 46, 44))

    def test_concert_fingerprints(self):
        path = Path(__file__).resolve().parents[1] / "research/opera-cadences.json"
        for case in json.loads(path.read_text()):
            with self.subTest(seed=case["seed"]):
                r = generate(
                    case["seed"],
                    home=case["home"],
                    playback=True,
                    instrument=case["instrument"],
                    cadence=True,
                )
                self.assertEqual(fingerprint(r["opening"]), case["sha256"])
                self.assertEqual("".join(map(str, r["flags"])), case["player_flags"])
                self.assertEqual(r["choice"], case["choice"])

    def test_c_major_label_survives(self):
        from research.performance import compose_through

        r = compose_through(1639, None, "cadence", playback=False)
        memory = r.subject.projection
        self.assertEqual((memory.chords[0], memory.keys[0]), (0, 34))

    def test_unplayable_rhythm_refreshes_chords(self):
        from research.performance import compose_through

        r = compose_through(1369, None, "cadence", playback=True)
        self.assertEqual(r.last.route, "skip")
        self.assertEqual(r.subject.projection.chords[0::5], (5, 10, 39))

    def test_opera(self):
        path = Path(__file__).resolve().parents[1] / "research/opera-openings.json"
        cases = [case for case in json.loads(path.read_text()) if "cadence" in case]
        self.assertTrue(cases)
        for case in cases:
            with self.subTest(seed=case["seed"]):
                p = opening(
                    case["seed"],
                    case["home"],
                    cadence=True,
                    late_at=case["connection"]["example_late_at"],
                    episode_late_at=case["continuation"]["example_late_at"],
                )
                checkpoint = case["cadence"]
                self.assertEqual(p.route, checkpoint["route"])
                self.assertEqual(p.part.offset + p.part.span, checkpoint["units"])
                self.assertEqual([row[-1] for row in p.opening], checkpoint["boundary"])
                self.assertEqual(fingerprint([row[:-1] for row in p.opening]), checkpoint["sha256"])
