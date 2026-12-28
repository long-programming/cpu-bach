"""Check the four-part invention independently at each audible change."""

import unittest
from itertools import combinations, groupby

from partita import invention, music, systems


class Invention(unittest.TestCase):
    def test_sounding_intervals(self):
        for seed in (*range(32), 42, 32768, 65535):
            score = music.compose("invention", seed)
            root = systems.Piece("invention", seed).root
            self.assertEqual(score.total, 32 * 96)
            self.assertEqual([i for i, _ in score.sections], [0, 8, 16, 24])
            now = [None] * 4
            end = [0] * 4
            snapshots = {}
            for tick, notes in groupby(score.notes, key=lambda n: n.start):
                before = now.copy()
                for n in notes:
                    self.assertEqual(tick, end[n.voice])
                    end[n.voice] = tick + n.duration + 1
                    now[n.voice] = n.pitch - root
                self.assertEqual(now, sorted(set(now), reverse=True))
                for pitch, (lo, hi) in zip(now, ((9, 21), (2, 16), (-7, 9), (-17, 2))):
                    self.assertTrue(lo <= pitch <= hi)
                snapshots[tick] = now.copy()
                if not tick:
                    continue
                for i, j in combinations(range(4), 2):
                    if (now[i] - before[i]) * (now[j] - before[j]) <= 0:
                        continue
                    interval = (before[i] - before[j]) % 12
                    if interval in (0, 7):
                        self.assertNotEqual(interval, (now[i] - now[j]) % 12)
            self.assertEqual(end, [score.total] * 4)
            self.assertEqual(snapshots[score.total - 144][3] % 12, 7)
            self.assertEqual([now[i] % 12 for i in (0, 3)], [0, 0])
            self.assertEqual({x % 12 for x in now}, {0, 4, 7})

    def test_entries_and_suspensions(self):
        # Check the notated pitches and timing, independently of the chosen moves.
        for seed in (0, 1, 2, 3, 6, 13, 14, 30, 42, 65535):
            score = music.compose("invention", seed)
            grid = {}
            for n in score.notes:
                for t in range(n.start, n.start + n.duration, 6):
                    grid[t, n.voice] = n.pitch
            for section in range(4):
                voices = []
                for bar in range(section * 8, section * 8 + 8, 2):
                    tick = bar * 96
                    times = (0, 6, 12, 24, 48) if section == 2 else (0, 12, 24, 36, 48)
                    (voice,) = [
                        v for v in range(4) if grid[tick + times[1], v] != grid[tick, v]
                    ]
                    voices.append(voice)
                    a, b, c, d, e = (grid[tick + t, voice] for t in times)
                    self.assertEqual((a, a), (c, e))
                    if bar == 0:
                        up = b > a
                    self.assertEqual(b > a, up if section in (0, 3) else not up)
                    self.assertLess((b - a) * (d - a), 0)
                    self.assertLessEqual(max(abs(b - a), abs(d - a)), 2)
                self.assertEqual(sorted(voices), [0, 1, 2, 3])
            for bar in range(1, 32, 4):
                tick = bar * 96
                (v,) = [i for i in range(4) if grid[tick + 24, i] != grid[tick, i]]
                self.assertLess(v, 3)
                self.assertEqual(grid[tick - 6, v], grid[tick, v])
                self.assertIn(grid[tick, v] - grid[tick + 24, v], (1, 2))
                self.assertIn((grid[tick, v] - grid[tick, 3]) % 12, (1, 2, 5, 10, 11))
                self.assertIn(
                    (grid[tick + 24, v] - grid[tick, 3]) % 12, (0, 3, 4, 8, 9)
                )

    def test_minimum_by_exhaustion(self):
        # Enumerate every path through the first two bars without pruning
        # prefixes with the same destination. Include the suspension and turn.
        for seed in (0, 1, 42):
            steps = invention.plan(systems.Piece("invention", seed).rng)
            rows = invention.layers(steps)[:5]
            steps = steps[:5]
            paths = [(s, 0) for s in rows[0]]
            for i, step in enumerate(steps[:-1]):
                edges = invention.transitions(
                    rows[i], rows[i + 1], step.figure, step.direction
                )
                paths = [
                    (
                        target,
                        cost
                        + move.cost
                        + 5 * (target[1] != steps[i + 1].preferred)
                        + 3 * (move.voice not in (-1, step.voice)),
                    )
                    for state, cost in paths
                    for start, target, move in edges
                    if start == state
                    and (step.figure != "turn" or move.voice == step.voice)
                ]
            costs = {c for _, c in paths}
            self.assertGreater(len(costs), 1)
            self.assertEqual(invention.solve(steps, rows)[2], min(costs))
