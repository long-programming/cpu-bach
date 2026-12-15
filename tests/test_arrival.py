import unittest

from research.development_sweep import generate
from research.performance import compose_through


class ArrivalTest(unittest.TestCase):
    def test_tonic_uses_no_draws(self):
        r = generate(0, arrival=True)
        self.assertEqual((r["route"], r["start"], r["span"]), ("direct", 110, 0))
        self.assertEqual(r["before"], r["state"])
        self.assertFalse(r["trials"])

    def test_ten_units_of_exchange(self):
        r = generate(1, arrival=True)
        self.assertEqual((r["route"], r["span"]), ("exchange", 10))
        self.assertEqual(r["state"], 2651053848)

    def test_both_draws_can_select_the_same_fragment(self):
        r = generate(836, arrival=True)
        self.assertEqual(r["sources"], (3, 3))
        self.assertEqual(r["scores"], (108, 140, 109))

    def test_relay_after_unplayable_model(self):
        r = generate(1369, arrival=True)
        self.assertEqual((r["route"], len(r["trials"])), ("relay", 34))
        self.assertEqual(r["trials"][16][4][0], 36)
        self.assertEqual(r["trials"][25][4][0], 41)

    def test_cross_key_after_empty_search(self):
        r = generate(2429, arrival=True)
        self.assertEqual(r["keys"][0], 36)
        self.assertEqual(r["keys"][-1], 2)
        self.assertEqual(r["scores"], (-17, -17, -33))

    def test_restored_variation_supplies_two_more_units(self):
        r = compose_through(3934, None, "arrival", playback=True)
        old = r.stages["modulation"]
        self.assertEqual(old.part.span, 6)
        self.assertEqual(old.carry.chords, (64, 5))
        self.assertEqual(r.last.part.indices[0], 5)
        self.assertEqual(r.subject.rng.state, 3647041484)
        r = generate(2180, arrival=True, playback=True)
        self.assertEqual(r["rhythms"][1][:2], (1, 5))
        self.assertEqual(r["state"], 1341725389)

    def test_repeated_inflection_consults_first_neighbour(self):
        r = generate(3428, arrival=True, playback=True)
        self.assertEqual(r["rhythms"][3], (1, 5, 1, 5, 1, 5, 1, 5, 1))
        self.assertEqual(r["state"], 1805108664)
