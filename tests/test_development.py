import unittest

from research.development_sweep import generate
from research.performance import fingerprint


class DevelopmentTest(unittest.TestCase):
    def test_six_routes(self):
        # Cursor, length, final stream state, number of searches and voicing scores.
        cases = {
            42: ("chain", 52, 12, 3876884195, 5, ()),
            1: ("exchange", 36, 6, 1225726347, 7, ()),
            1212: ("relay", 50, 6, 4043601944, 18, ()),
            0: ("dominants", 46, 12, 3930680854, 36, (-352, -256, -416)),
            9: ("fifths", 34, 10, 1200612174, 25, (-288, -192, -64)),
            36: ("free", 38, 6, 1074844105, 11, (150, 150, 150)),
        }
        for seed, expected in cases.items():
            with self.subTest(seed=seed):
                r = generate(seed)
                self.assertEqual(
                    (r["route"], r["start"], r["span"], r["state"], len(r["trials"]), r["scores"]),
                    expected,
                )
                self.assertEqual(r["abandoned"], seed == 9)
                for row in r["opening"]:
                    self.assertEqual(len(row), (r["start"] + r["span"]) * r["width"] + 1)

    def test_search_history(self):
        # The search limit spans consecutive windows. An abandoned chain
        # can constrain both the harmony and the final minor inflections.
        for seed, digest in {
            429: "0cc7422f8550e775e23c24ba9aad074eb32e8e8b657b525b53edca98a3017692",
            873: "10a9523952c40ac6a90c639a8dd7ccc2e75890856bf127699d588d492554a009",
            2917: "b3d7b2272ea0d6384e5ce62e403e9bf573dce5dde88b2fafec57eaf2d983cfed",
        }.items():
            with self.subTest(seed=seed):
                self.assertEqual(fingerprint(generate(seed)["opening"]), digest)

    def test_octave_change_after_silence(self):
        for seed, trial, pitch in ((455, 34, 41), (2771, 4, 48)):
            with self.subTest(seed=seed):
                r = generate(seed, playback=True)
                self.assertEqual(r["trials"][trial][4][0], pitch)
