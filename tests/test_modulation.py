import json
import unittest
from pathlib import Path

from partita.planner import Stream
from research.development_sweep import generate
from research.performance import compose_through, fingerprint


class ModulationTest(unittest.TestCase):
    def test_pivot_and_open_ending(self):
        r = generate(1, modulation=True)
        self.assertEqual((r["route"], r["start"], r["span"]), ("chain", 92, 8))
        self.assertEqual(r["keys"], (41, 41) + (0,) * 7)
        self.assertEqual(r["chords"][-1], 34)
        self.assertEqual(r["state"], 2128631049)

    def test_join_a_progression_in_progress(self):
        fifths = generate(23, modulation=True)
        self.assertEqual(fifths["route"], "fifths")
        self.assertEqual(fifths["chords"][::2], (36, 68, 41, 73, 2, 118, 7))
        short = generate(69, modulation=True)
        self.assertEqual(short["route"], "dominants")
        self.assertEqual(short["chords"], (0, 0, 64, 64, 5))

    def test_failed_cadence_still_demands_tonic(self):
        r = generate(2293, modulation=True)
        self.assertEqual(r["route"], "relay")
        self.assertEqual(r["chords"][-3:], (34, 68, 41))
        self.assertEqual(r["marks"][-1], 32)
        self.assertEqual(r["state"], 681257272)

    def test_bass_retry_in_compound_meter(self):
        r = generate(2857, modulation=True)
        self.assertEqual(r["width"], 6)
        self.assertEqual(
            [(t[0], t[3]) for t in r["trials"][-3:]], [(3, False), (3, True), (1, True)]
        )
        self.assertEqual(r["rhythms"][3], (17,) * 8 + (1,))

    def test_no_winning_voicing(self):
        r = generate(465, modulation=True)
        self.assertTrue(r["abandoned"])
        self.assertEqual((r["route"], r["scores"]), ("free", ()))
        self.assertEqual(r["chords"], (5, 0, 64, 64, 5, 0, 0))
        self.assertEqual(r["state"], 1678723905)
        s = compose_through(598, None, "modulation", playback=True)
        prior = s.stages["bass_return"]
        self.assertEqual(prior.part.grid[0][5], 50)
        self.assertEqual(prior.saved.grid[0][5], 51)
        self.assertEqual(s.last.part.grid[0][5], 50)
        self.assertEqual(s.subject.rng.state, 1823443775)
        # A delayed attack just beyond the six units still constrains the fill.
        r = generate(2180, playback=True, modulation=True)
        self.assertEqual(r["state"], 58639128)
        self.assertEqual(r["rhythms"][1][-2], 14)

    def test_inversion_keeps_original_fragment_rank(self):
        r = generate(3357, modulation=True)
        self.assertEqual(r["scores"], (128, 128, 128))
        self.assertEqual(r["opening"][1][12:16], (48, 50, 48, 46))

    def test_second_grade_can_keep_the_same_fragment_twice(self):
        from research.episode import reprise_fragments

        r = compose_through(836, None, "reprise", playback=False)
        self.assertEqual(reprise_fragments(r.subject, r.last, 1)[:2], [3, 3])
        r = compose_through(2324, None, "reprise", playback=False)
        self.assertEqual(reprise_fragments(r.subject, r.last, 2)[:2], [0, 4])

    def test_live_strings_at_unit_84(self):
        path = Path(__file__).resolve().parents[1] / "research/opera-modulations.json"
        (c,) = json.loads(path.read_text())
        r = generate(
            c["seed"], home=c["home"], instrument=c["instrument"], playback=True, modulation=True
        )
        self.assertEqual(r["start"] + r["span"], c["units"])
        self.assertEqual(fingerprint(r["opening"]), c["sha256"])
        self.assertEqual([row[-1] for row in r["opening"]], c["boundary"])
        rng = Stream(r["state"])
        for _ in range(c["later_draws"]):
            rng.draw(3)
        self.assertEqual(rng.state, c["frame_state"])
