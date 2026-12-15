import json
import unittest
from pathlib import Path

from research.development_sweep import generate
from research.episode import motif
from research.performance import compose_through, fingerprint


class ResolutionTest(unittest.TestCase):
    def test_upper_voice_routes(self):
        r = generate(42, resolution=True)
        self.assertEqual((r["route"], r["start"], r["span"]), ("link", 104, 2))
        self.assertEqual([t[0] for t in r["trials"]], [1, 3, 0])
        self.assertEqual(r["state"], 16174809)
        r = generate(1, resolution=True)
        self.assertEqual((r["route"], r["span"]), ("variations", 6))
        self.assertEqual(r["scores"], ((-31, -31, -30), (-256,)))
        self.assertEqual(r["state"], 1463001918)

    def test_prepared_tie_is_scored_as_c(self):
        # In 99, the tied upper note coincides with C. In 290 it coincides with B.
        self.assertEqual(generate(99, resolution=True)["scores"][-1], (-96,))
        self.assertEqual(generate(290, resolution=True)["scores"][-1], (-224,))

    def test_reassess_the_subject_after_pitch_changes(self):
        from dataclasses import replace

        r = compose_through(2324, None, "resolution", playback=False)
        self.assertEqual(motif(r.subject), 4)
        self.assertEqual(motif(replace(r.subject, grid=r.stages["response"].opening)), 0)
        self.assertEqual(r.last.route, "exchange")
        self.assertEqual(r.last.scores, ((-3, -3, -3),))

    def test_earlier_accompaniment_keeps_its_last_index(self):
        r = generate(3430, playback=True, resolution=True)
        self.assertEqual(r["indices"], (6, -1, -1, -1))
        self.assertEqual(r["state"], 1925049227)

    def test_exchange_rereads_the_source(self):
        r = compose_through(83, None, "resolution", playback=False)
        self.assertEqual(r.stages["response"].opening[0][9:11], (41, 43))
        self.assertEqual(r.last.opening[0][9:11], (42, 44))

    def test_opera_concerts_reach_unit_70(self):
        path = Path(__file__).resolve().parents[1] / "research/opera-resolutions.json"
        for c in json.loads(path.read_text()):
            with self.subTest(seed=c["seed"]):
                r = generate(
                    c["seed"],
                    home=c["home"],
                    instrument=c["instrument"],
                    playback=True,
                    resolution=True,
                )
                self.assertEqual(r["start"] + r["span"], 70)
                self.assertEqual(r["route"], c["route"])
                self.assertEqual(fingerprint(r["opening"]), c["sha256"])
                self.assertEqual(r["state"], c["frame_state"])
