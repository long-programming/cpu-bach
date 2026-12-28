"""Check the notes of the exported parts independently of the optimizer."""

from itertools import combinations, product
import unittest
from partita import counterpoint as cp, music, systems


class Counterpoint(unittest.TestCase):
    def test_canon(self):
        for seed in range(128):
            score = music.compose("canon", seed)
            leader = [
                (n.start + 96, n.pitch - 12, n.duration)
                for n in score.notes
                if not n.voice
            ]
            echo = [(n.start, n.pitch, n.duration) for n in score.notes if n.voice]
            self.assertEqual(leader, echo)
            notes = {n.start: n.pitch for n in score.notes if not n.voice}
            for t, pitch, _ in echo:
                if t in notes:
                    self.assertIn(notes[t] - pitch, (3, 4, 8, 9, 15, 16))

    def test_search(self):
        for mode in ("counterpoint", "fugue"):
            improvements = 0
            for seed in range(128):
                score = music.compose(mode, seed)
                root = systems.Piece(mode, seed).root
                notes = {}
                for n in score.notes:
                    for i in range(n.start, n.start + n.duration, 24):
                        notes.setdefault(i, []).append((n.voice, n.pitch - root))
                old = []
                cost = 0
                for t in range(0, score.total, 24):
                    parts = sorted(notes[t])
                    expected = min(4, t // 192 + 1) if mode == "fugue" else 4
                    self.assertEqual([v for v, _ in parts], list(range(expected)))
                    new = [x for _, x in parts]
                    for pitch, (low, high) in zip(
                        new, ((9, 21), (2, 16), (-7, 9), (-17, 2))
                    ):
                        self.assertTrue(low <= pitch <= high)
                    self.assertEqual(new, sorted(set(new), reverse=True))
                    diffs = [b - a for a, b in zip(old, new)]
                    if diffs:
                        cost += sum(
                            2 if d == 0 else 1 + max(0, abs(d) - 2) ** 2 for d in diffs
                        )
                        if diffs[0] * diffs[-1] > 0:
                            cost += 3
                    for a, b in combinations(range(len(diffs)), 2):
                        if diffs[a] * diffs[b] > 0 and (old[a] - old[b]) % 12 in (0, 7):
                            self.assertNotEqual(
                                (old[a] - old[b]) % 12, (new[a] - new[b]) % 12
                            )
                    if t >= score.total - 48:
                        self.assertEqual(
                            new[-1] % 12, 7 if t == score.total - 48 else 0
                        )
                    old = new
                self.assertEqual(new[0] % 12, 0)
                words = score.decisions[0].split()
                self.assertEqual(cost, int(words[-4]))
                self.assertLessEqual(cost, int(words[-1]))
                improvements += cost < int(words[-1])
            self.assertGreater(improvements, 0)

    def test_optimality_by_enumeration(self):
        layers = [cp.layer(0, k)[::3] for k in (7, 9, 8, 7)]
        paths = []
        for sequence in product(*layers):
            costs = [cp.cost(a, b) for a, b in zip(sequence, sequence[1:])]
            if None not in costs:
                paths.append(sum(costs))
        self.assertEqual(cp.optimize(layers)[1], min(paths))
