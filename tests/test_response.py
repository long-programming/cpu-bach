import json
import unittest
from pathlib import Path

from partita.planner import Stream
from research.development_sweep import generate
from research.performance import compose_through, fingerprint


class ResponseTest(unittest.TestCase):
    def test_direct_imitation_of_inversion(self):
        r = generate(2, response=True)
        self.assertEqual((r["route"], r["start"], r["span"]), ("direct", 74, 6))
        self.assertEqual(r["scores"], (-17, -17, -16))
        self.assertEqual([t[0] for t in r["trials"]], [0, 0, 0, 1, 3])
        self.assertEqual(r["state"], 545612874)

    def test_rejected_melody_changes_the_stream(self):
        r = generate(11, response=True)
        self.assertTrue(r["abandoned"])
        self.assertEqual(r["scores"], (-64,))
        self.assertEqual(
            [t[:2] for t in r["trials"]], [(0, 4), (0, 4), (1, 4), (1, 2), (3, 2), (3, 4)]
        )
        self.assertEqual(r["opening"][1][242], 45)
        self.assertEqual(r["state"], 1671869433)

    def test_long_subject_goes_straight_to_bridge(self):
        r = generate(42, response=True)
        self.assertEqual((r["route"], r["start"], r["span"]), ("bridge", 94, 10))
        self.assertFalse(r["abandoned"])
        self.assertEqual(r["scores"], ())
        self.assertEqual(r["chords"][:3], (43, 65, 38))
        self.assertEqual(r["chords"][-1], 6)
        self.assertEqual(r["state"], 131479189)

    def test_rereading_inversion_can_change_the_previous_bass(self):
        r = compose_through(413, None, "response", playback=False)
        self.assertEqual(r.stages["reprise"].opening[3][206], 28)
        self.assertEqual(r.last.opening[3][206], 27)

    def test_borrowed_attacks_and_residual_note(self):
        self.assertEqual(generate(620, response=True)["rhythms"][0][-4:], (4, 5, 5, 1))
        r = generate(697, playback=True, response=True)
        self.assertEqual(r["rhythms"][0][:2], (1, 0))
        self.assertEqual(r["opening"][0][240], 50)

    def test_opera_responses(self):
        path = Path(__file__).resolve().parents[1] / "research/opera-responses.json"
        for c in json.loads(path.read_text()):
            with self.subTest(seed=c["seed"]):
                r = generate(
                    c["seed"],
                    home=c["home"],
                    instrument=c["instrument"],
                    playback=True,
                    response=True,
                )
                self.assertEqual(r["start"] + r["span"], c["units"])
                self.assertEqual(r["route"], c["route"])
                self.assertEqual(fingerprint(r["opening"]), c["sha256"])
                rng = Stream(r["state"])
                for _ in range(c["later_draws"]):
                    rng.draw(3)
                self.assertEqual(rng.state, c["frame_state"])
