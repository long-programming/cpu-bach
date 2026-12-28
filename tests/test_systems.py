"""Musical invariants and deterministic output of the composition systems."""

import unittest
from collections import Counter

from partita import music, systems


class Systems(unittest.TestCase):
    def test_registry(self):
        modes = [m for _, members in music.GROUPS for m in members]
        self.assertCountEqual(modes, list(music.MODES) + ["arm"])
        self.assertEqual(set(modes), set(music.LABELS))
        self.assertEqual(set(music.SYSTEMS), set(systems.GENERATORS))
        self.assertEqual(music.GROUPS[0][1][0],"arm")
        self.assertIn("Classic",music.LABELS["arm"])

    def test_score_contract(self):
        for mode in music.SYSTEMS:
            for seed in (0, 1, 2, 17, 42, 12345, 32768, 65535):
                with self.subTest(mode=mode, seed=seed):
                    score = music.compose(mode, seed)
                    self.assertEqual(score, music.compose(mode, seed))
                    self.assertNotEqual(
                        score.notes, music.compose(mode, seed ^ 1).notes
                    )
                    self.assertTrue(score.notes)
                    self.assertEqual(score.notes, sorted(score.notes))
                    self.assertEqual(score.sections[0][0], 0)
                    last = {}
                    for n in score.notes:
                        self.assertTrue(
                            0 <= n.voice < 4
                            and 0 < n.velocity < 128
                            and 0 <= n.pitch < 128
                        )
                        self.assertGreaterEqual(n.start, last.get(n.voice, 0))
                        self.assertGreater(n.duration, 0)
                        last[n.voice] = n.start + n.duration
                        self.assertLessEqual(last[n.voice], score.total)

    def test_markov(self):
        for seed in range(16):
            p = systems.Piece("markov", seed)
            systems.markov(p)
            roots = [p.pitch(i - 7) for i in range(7)]
            bass = [
                roots.index(n.pitch)
                for n in p.score.notes
                if n.voice == 2 and n.start % 96 == 0
            ]
            self.assertEqual(len(bass), 32)
            for bar, root in enumerate(bass):
                i = bar % 8
                if i in (0, 6, 7):
                    self.assertEqual(root, 4 if i == 6 else 0)
                else:
                    self.assertIn(root, systems.HARMONY[bass[bar - 1]])

    def test_cellular(self):
        self.assertEqual(systems.evolve((1, 0, 0, 0, 0), 90), (0, 1, 0, 0, 1))
        s = music.compose("cellular", 42)
        rule = int(s.decisions[0].split()[1])
        attacks = {n.start for n in s.notes if n.voice == 0}
        rows = [
            tuple(int(bar * 96 + i * 6 in attacks) for i in range(16))
            for bar in range(31)
        ]
        for prev, current in zip(rows, rows[1:]):
            expected = systems.evolve(prev, rule)
            self.assertEqual(current, expected if any(expected) else rows[0])

    def test_even_spacing(self):
        for hits in range(1, 17):
            for phase in range(16):
                seq = systems.pulses(hits, 16, phase)
                self.assertEqual(len(seq), hits)
                gaps = [b - a for a, b in zip(seq, seq[1:] + [seq[0] + 16])]
                self.assertLessEqual(max(gaps) - min(gaps), 1)

    def test_fractal(self):
        bends = [1, -1, 0, 1, -1, 3]
        full = systems.subdivide(0, 0, 6, bends)
        self.assertEqual(len(full), 64)
        self.assertEqual(full[::2], systems.subdivide(0, 0, 5, bends[1:]))
        mel = [n.pitch for n in music.compose("fractal", 42).notes if n.voice == 0]
        self.assertEqual(mel[:60], mel[192:252])
        self.assertEqual(mel[1:64][::-1], mel[129:192])

    def test_cloud(self):
        for seed in range(8):
            counts = Counter(
                n.start // 96 for n in music.compose("stochastic", seed).notes
            )
            self.assertGreater(counts[15] + counts[16], counts[0] + counts[31])

    def test_bells(self):
        for seed in range(8):
            p = systems.Piece("tintinnabuli", seed)
            systems.tintinnabuli(p)
            triad = {p.pitch(d) % 12 for d in (0, 2, 4)}
            bells = {n.start: n.pitch for n in p.score.notes if n.voice == 1}
            for n in p.score.notes:
                if n.voice == 0:
                    bell = bells[n.start]
                    self.assertIn(bell % 12, triad)
                    self.assertNotEqual(n.pitch, bell)
                    self.assertLessEqual(abs(n.pitch - bell), 9)

    def test_serial_forms(self):
        for seed in range(8):
            s = music.compose("serial", seed)
            pcs = [n.pitch % 12 for n in s.notes]
            self.assertEqual(len(pcs), 96)
            for i in range(8):
                group = pcs[i * 12 : (i + 1) * 12]
                self.assertEqual(sorted(group), list(range(12)))
                # Check the ordered intervals without relying on the transformation helper.
                diffs = [(b - a) % 12 for a, b in zip(group, group[1:])]
                if not i:
                    prime = diffs
                reference = prime[::-1] if i % 4 >= 2 else prime
                if i % 4 in (1, 2):
                    reference = [-x % 12 for x in reference]
                self.assertEqual(diffs, reference)
