import json
import unittest
from pathlib import Path

from partita.planner import Stream
from research.development_sweep import generate
from research.performance import compose_through, fingerprint


class RepriseTest(unittest.TestCase):
    def test_copy_after_compressed_cadence(self):
        r = generate(42, reprise=True)
        self.assertEqual((r["route"], r["start"], r["span"]), ("upper", 86, 8))
        self.assertEqual(r["opening"][0][-33:-24], (50, -1, 47, -1, 42, -1, 38, -1, 40))
        self.assertEqual(r["opening"][1][-25:-21], (0, -1, -1, -1))
        self.assertEqual(r["rhythms"][3], (5,) * 8 + (1,))
        self.assertEqual(r["state"], 968767863)

    def test_inversion(self):
        r = generate(2, reprise=True)
        self.assertEqual((r["route"], r["start"], r["span"]), ("inverted middle", 68, 6))
        self.assertEqual(r["scores"], (-5, -6, -6))
        self.assertEqual(tuple(t[0] for t in r["trials"]), (1, 1, 1, 3))
        self.assertEqual(r["opening"][1][-25:-16], (33, -1, 33, -1, 29, -1, -1, -1, 33))
        self.assertEqual(r["state"], 168385852)

    def test_inversion_can_change_the_original_subject(self):
        r = compose_through(52, None, "reprise", playback=False)
        self.assertEqual(r.last.route, "inverted upper")
        self.assertEqual(r.stages["cadence"].opening[0][15], 53)
        self.assertEqual(r.last.opening[0][15], 54)

    def test_octave_adjustment_retains_arrival(self):
        r = generate(161, reprise=True)
        self.assertEqual(r["scores"], (-64, -29, -34))
        self.assertEqual(r["trials"][0][4][::4], (31, 38, 33, 33, 36, 35, 36))
        self.assertEqual(r["state"], 2119370304)

    def test_longer_draft_reaches_endpoint(self):
        r = generate(1570, reprise=True)
        self.assertEqual(r["route"], "middle")
        self.assertEqual(r["rhythms"][0], (5, 0, 0, 7, 1))
        self.assertEqual(r["opening"][0][-1], 40)
        self.assertEqual(r["opening"][3][-1], 24)

    def test_key_change_exempts_bass_from_first_vote(self):
        r = generate(1219, reprise=True)
        self.assertEqual(r["opening"][3][-25:-19], (23, -1, 21, 23, -1, 26))

    def test_compression_preserves_a_later_harmony_constraint(self):
        r = generate(67, playback=True, reprise=True)
        self.assertEqual(r["scores"], (-125, -126, -125))
        self.assertEqual([t[3] for t in r["trials"][:-1]], [False, True, True, False, True])
        self.assertEqual(r["state"], 928989201)

    def test_next_attack_in_opera(self):
        path = Path(__file__).resolve().parents[1] / "research/opera-reprises.json"
        for case in json.loads(path.read_text()):
            with self.subTest(seed=case["seed"]):
                r = generate(
                    case["seed"],
                    home=case["home"],
                    instrument=case["instrument"],
                    playback=True,
                    reprise=True,
                )
                self.assertEqual(r["start"] + r["span"], case["units"])
                self.assertEqual(fingerprint([row[:-1] for row in r["opening"]]), case["sha256"])
                self.assertEqual(
                    [row[-1] for row in r["opening"]],
                    [case["boundary"][0], 0, 0, case["boundary"][3]],
                )
                rng = Stream(r["state"])
                for _ in range(8):
                    rng.draw(3)
                self.assertEqual(rng.state, case["frame_state"])
