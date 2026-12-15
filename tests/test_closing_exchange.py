import json
import unittest
from pathlib import Path

from research.development_sweep import generate
from research.performance import compose_through, fingerprint


class ClosingExchangeTest(unittest.TestCase):
    def test_voicing_reaches_beyond_the_stretto(self):
        r = compose_through(0, None, "closing_exchange", playback=False)
        self.assertEqual(r.stages["stretto"].carry.tails[3], (28, 0))
        self.assertEqual(r.last.route, "relay")
        self.assertFalse(r.last.trials[0][3])
        self.assertEqual(r.subject.rng.state, 4252544212)

    def test_cadence_compression(self):
        r = generate(2, closing_exchange=True)
        self.assertEqual((r["route"], r["span"]), ("exchange + compressed", 8))
        self.assertEqual([(v, n) for v, n, *_ in r["trials"][-3:]], [(3, 4), (1, 4), (0, 4)])
        self.assertEqual(r["chords"][-3:], (5, 68, 41))
        self.assertEqual(r["state"], 3963179122)

    def test_shared_mark(self):
        r = generate(60, closing_exchange=True)
        self.assertEqual(r["marks"][0], 42)
        self.assertEqual(r["state"], 2002050469)

    def test_earlier_rhythm_influences_the_bass(self):
        r = generate(85, closing_exchange=True)
        self.assertEqual(r["state"], 43639015)
        self.assertEqual(r["route"], "exchange")

    def test_short_relay_leaves_room_for_cadence(self):
        r = compose_through(1714, None, "closing_exchange", playback=False)
        self.assertEqual(r.last.route, "relay + compressed")
        self.assertEqual(r.last.part.span, 6)
        self.assertEqual(r.stages["stretto"].part.indices[4], 0)
        self.assertEqual(r.last.part.indices[0], -1)
        self.assertEqual(r.subject.rng.state, 4267919578)

    def test_strings_through_unit_98(self):
        path = Path(__file__).resolve().parents[1] / "research" / "opera-closing-exchanges.json"
        (case,) = json.loads(path.read_text())
        r = generate(
            case["seed"],
            home=case["home"],
            instrument=case["instrument"],
            playback=True,
            closing_exchange=True,
        )
        self.assertEqual(r["route"], "exchange + ordinary")
        self.assertEqual(r["start"] + r["span"], 98)
        self.assertEqual(fingerprint(r["opening"]), case["sha256"])
        self.assertEqual(r["state"], 4080177932)
