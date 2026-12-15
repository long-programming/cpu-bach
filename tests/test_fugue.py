import unittest

from partita import midi
from partita.planner import plan
from research.fugue import (
    accompany,
    answer,
    bridge,
    duet,
    exchange,
    opening_pair,
    pulse,
    subject,
)
from research.opening import render


class FugueTest(unittest.TestCase):
    def test_major_answer(self):
        f, lines, filled = opening_pair(42)
        self.assertTrue(filled)
        self.assertEqual(pulse(f, plan(42).mask), 44)
        self.assertEqual(f.rng.state, 4209879964)
        self.assertEqual(len(lines[0]), 18 * f.width + 1)
        entrances = [next(i for i, n in enumerate(row) if n > 0) for row in lines]
        self.assertEqual(entrances, [42, 2])
        self.assertEqual(lines[0][40:], tuple(n + 7 if n > 0 else n for n in f.grid[f.voice]))
        music = render(f, dict(enumerate(lines)))
        self.assertEqual({n.voice for n in music.notes}, {0, 1})
        self.assertTrue(midi.encode(music, 90, [6, 6]).startswith(b"MThd"))

    def test_common_minor_vote(self):
        f = subject(873)
        link, _ = bridge(f)
        entry = answer(f, link)
        self.assertEqual(entry.shift, -5)
        part, ok = accompany(f, link, entry)
        self.assertTrue(ok)
        self.assertEqual(part.chords[-1], entry.key & 15)
        lines = duet(f, link, part)
        self.assertEqual(sum(x != y for a, b in zip(lines, part.grid) for x, y in zip(a, b)), 2)
        self.assertEqual(part.rng.state, 527834539)

    def test_partial_fill(self):
        f, lines, filled = opening_pair(78)
        self.assertFalse(filled)
        self.assertEqual(f.rng.state, 3095456873)
        self.assertEqual(lines[f.voice][-10:], (36, 0, 0, 35, 0, 0, 47, 0, 0, 40))

    def test_delayed_imitation(self):
        f, lines, filled = opening_pair(1)
        self.assertTrue(filled)
        self.assertEqual(len(lines[0]), 49)
        self.assertEqual(lines[1][24:29], (0, 0, 36, -1, 31))
        self.assertEqual(f.rng.state, 3589305373)

    def test_rejected_imitation_keeps_its_draws(self):
        f = subject(30)
        x = exchange(f)
        self.assertFalse(x.trial.accepted)
        self.assertEqual(x.link.span, 2)
        self.assertEqual(f.rng.state, 2014216708)

    def test_last_tried_minor_mode(self):
        f = subject(2043)
        result = exchange(f)
        self.assertFalse(result.trial.accepted)
        self.assertEqual(result.trial.state, 3626600249)

    def test_minor_segment_in_a_major_answer(self):
        f = subject(457)
        x = exchange(f)
        self.assertTrue(x.trial.accepted)
        self.assertEqual(x.partner.local_keys, (0, 36, 36, 36, 36, 7, 7))
        self.assertEqual(x.lines[1][6], 38)
        self.assertEqual(x.lines[1][10], 37)
        self.assertEqual(x.lines[0][19], 50)
