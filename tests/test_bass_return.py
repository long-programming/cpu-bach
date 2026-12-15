import json
import unittest
from pathlib import Path

from partita.planner import Stream
from research.development_sweep import generate
from research.performance import compose_through, fingerprint


class BassReturnTest(unittest.TestCase):
    def test_bass_takes_inverted_subject(self):
        r = generate(2, bass_return=True)
        self.assertEqual((r["route"], r["start"], r["span"]), ("inversion", 84, 6))
        self.assertEqual(r["opening"][3][-8:], (-1, 19, 26, 22, -1, -1, 19, 21))
        self.assertEqual(r["state"], 2572026713)

    def test_unheard_attack_influences_ranking(self):
        r = compose_through(15, None, "bass_return", playback=False)
        self.assertEqual(r.stages["resolution"].carry.tails[0][0], 42)
        self.assertEqual(r.last.scores, (-32,))
        self.assertEqual(r.last.part.grid[0][:4], [38, 37, 42, 43])
        self.assertEqual(r.last.masks[0][0], 15)

    def test_minor_register_shift(self):
        for seed, score in [(25, -128), (135, -32)]:
            r = generate(seed, bass_return=True)
            self.assertEqual(r["scores"], (score,))

    def test_rereading_the_answer_changes_earlier_bass(self):
        r = compose_through(1, None, "bass_return", playback=False)
        for tick in (308, 312):
            self.assertEqual(r.stages["resolution"].opening[3][tick], 39)
            self.assertEqual(r.last.opening[3][tick], 38)

    def test_omitted_variation_retains_prepared_attack(self):
        r = generate(2, playback=True, instrument=8, bass_return=True)
        self.assertEqual(r["rhythms"][0], (3, 0, 0, 0, 0, 0, 0))
        self.assertEqual(r["indices"], (-1,) * 6)
        self.assertEqual([t[0] for t in r["trials"]], [1])
        self.assertEqual(r["state"], 3502925261)

    def test_abandoned_chain_survives_the_second_subject(self):
        r = compose_through(34, None, "bass_return", playback=True, instrument=8)
        tail = r.stages["reprise"].carry
        self.assertEqual((tail.tails[0][7], tail.tails[3][7]), (53, 33))
        self.assertEqual(r.stages["response"].scores, (-137, 7))
        self.assertEqual(r.stages["reprise"].masks[0][-1], 5)
        self.assertEqual(r.last.masks[3][-1], 1)
        self.assertEqual(r.subject.rng.state, 322355805)

    def test_strings_frame_at_unit_74(self):
        path = Path(__file__).resolve().parents[1] / "research/opera-bass-returns.json"
        (c,) = json.loads(path.read_text())
        r = generate(
            c["seed"], home=c["home"], instrument=c["instrument"], playback=True, bass_return=True
        )
        self.assertEqual(r["start"] + r["span"], c["units"])
        self.assertEqual(fingerprint([row[:-1] for row in r["opening"]]), c["sha256"])
        self.assertEqual([row[-1] for row in r["opening"]], [0, 36, 0, 20])
        self.assertEqual(c["boundary"], [48, 36, 0, 20])
        rng = Stream(r["state"])
        for _ in range(c["later_draws"]):
            rng.draw(3)
        self.assertEqual(rng.state, c["frame_state"])
