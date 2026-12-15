import unittest

from partita import midi
from research.bass import trio
from research.fugue import exchange, subject
from research.opening import render
from research.sequence import close_tone, modulate, profile, shifted
from research.sequence_sweep import generate


class SequenceTest(unittest.TestCase):
    def test_alternating_model(self):
        f = subject(42)
        x = exchange(f)
        t, d = trio(f, x)
        result = modulate(f, x, t, d)
        p = result.part
        self.assertEqual((p.offset, p.span), (30, 14))
        self.assertEqual(p.local_keys, (7,) * 4 + (43,) * 11)
        self.assertEqual(p.chords[-2:], [70, 43])
        self.assertEqual(result.opening[3][-5:], (34, 18, 30, -1, 26))
        self.assertEqual(result.before, 1773601742)
        self.assertEqual(f.rng.state, 1669304885)
        self.assertEqual(len(result.trials), 11)
        self.assertFalse(result.fallback)
        song = render(f, dict(enumerate(result.opening)))
        self.assertEqual({n.voice for n in song.notes}, {0, 1, 3})
        self.assertTrue(midi.encode(song, 90, [6] * 4).startswith(b"MThd"))

    def test_retry_bass(self):
        r = generate(28)
        self.assertEqual(r["attempts"], 4)
        self.assertTrue(r["bass_retry"])
        self.assertFalse(r["trials"][-2][3])
        self.assertTrue(r["filled"])
        self.assertEqual(r["rhythms"][3], (5,) * 10 + (1,))
        self.assertEqual(r["state"], 151496743)

    def test_six_unit_fallback(self):
        for seed, attempts, count, state in (
            (1, 1, 21, 3948601322),
            (113, 4, 34, 2936893806),
            (143, 4, 23, 2310350923),
            (1280, 4, 27, 2045757939),
        ):
            with self.subTest(seed=seed):
                r = generate(seed)
                self.assertTrue(r["fallback"])
                self.assertEqual((r["span"], r["attempts"]), (6, attempts))
                self.assertEqual(len(r["trials"]), count)
                self.assertEqual(r["state"], state)
                self.assertEqual(r["keys"][-1], r["chords"][-1])

    def test_carrying_context_across_the_boundary(self):
        for seed, state in (
            (3357, 322467110),
            (1390, 4056774681),
            (312, 4230698525),
            (3, 1091573892),
        ):
            with self.subTest(seed=seed):
                r = generate(seed)
                self.assertFalse(r["fallback"])
                self.assertEqual(r["state"], state)
                self.assertEqual(
                    {len(row) for row in r["opening"]}, {1 + r["width"] * (r["start"] + r["span"])}
                )
        self.assertEqual(generate(312)["opening"][0][104], 42)
        self.assertEqual(generate(3970)["opening"][0][13], -1)

    def test_phrase_rules(self):
        self.assertEqual(profile([43, -1, 43, 45, 0, 48, 49]), (5, 6, 2))
        self.assertEqual(close_tone(0, 41), 48)
        self.assertEqual(close_tone(3, 41), 21)
        self.assertEqual(shifted(7, 7, 1), 41)
        self.assertEqual(shifted(7, 7, 3), 0)
        self.assertEqual(shifted(70, 43, -1), -1)
