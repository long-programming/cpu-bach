import json
import unittest
from pathlib import Path

from research.development_sweep import generate
from research.performance import compose_through, fingerprint


class StrettoTest(unittest.TestCase):
    def test_overlap_and_complement(self):
        r = generate(0, stretto=True)
        self.assertEqual((r["start"], r["span"]), (110, 6))
        self.assertEqual(r["scores"], (-205, -204, -202))
        self.assertEqual(
            [(v, n) for v, n, *_ in r["trials"]], [(1, 4), (0, 4), (3, 2)] * 3 + [(3, 4), (1, 2)]
        )
        self.assertEqual(r["state"], 1099278136)

    def test_two_readings_change_different_notes(self):
        for seed, v, i, old, new in ((52, 0, 15, 53, 54), (76, 1, 4, 44, 43)):
            r = compose_through(seed, None, "stretto", playback=False)
            self.assertEqual(r.stages["arrival"].opening[v][i], old)
            self.assertEqual(r.last.opening[v][i], new)

    def test_retry_keeps_tie_in_middle_voice(self):
        r = generate(1480, stretto=True)
        self.assertEqual(r["trials"][5][2:4], (2175702906, True))
        self.assertEqual(r["trials"][5][-1][:4], (45, 54, 52, 50))
        self.assertEqual(r["state"], 597495063)

    def test_silent_top_retains_previous_mask(self):
        for seed, playback, mask in ((29, False, 0), (113, True, 1)):
            r = generate(seed, playback=playback, stretto=True)
            t = r["start"] * r["width"]
            self.assertEqual(r["opening"][0][t : t + 4], (0, -1, -1, -1))
            self.assertEqual(r["rhythms"][0][0], mask)

    def test_opera_frame_after_eleven_more_draws(self):
        from partita.planner import Stream

        source = Path(__file__).resolve().parents[1] / "research" / "opera-strettos.json"
        (case,) = json.loads(source.read_text())
        r = generate(
            case["seed"],
            home=case["home"],
            instrument=case["instrument"],
            playback=True,
            stretto=True,
        )
        self.assertEqual(r["start"] + r["span"], case["units"])
        self.assertEqual(fingerprint(r["opening"]), case["sha256"])
        self.assertEqual(r["state"], 266405228)
        self.assertEqual(len(r["trials"]), 20)
        stream = Stream(r["state"])
        for _ in range(case["later_draws"]):
            stream.draw(2)
        self.assertEqual(stream.state, case["frame_state"])
