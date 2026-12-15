"""Disc-free regression tests of the reconstructed musical decisions."""

import unittest
from collections import defaultdict

from partita.planner import Stream, plan
from research.harmony import boundary, diatonic, vertical
from research.melody import FAIL
from research.melody import search as melody
from research.progression import Plan, State, preferences, project, search, weight
from research.rhythm import initial_mask, vary
from research.subject import alternatives, prepare, window
from research.voicing import Best, Passage, snap
from research.voicing import search as voicing


class Searches(unittest.TestCase):
    def test_pattern_route(self):
        setup = plan(42)
        f = prepare(42)
        state = alternatives(f, 1)
        choices = {k: v for k, v in zip(state.options, state.values) if v > -9999}
        self.assertEqual((f.rng.draws, f.rng.state, f.voice), (211, 4242312996, 1))
        self.assertEqual(list(f.pair_pattern), [4, 5] * 4)
        self.assertEqual(vary(list(f.pair_pattern), 2, 2), [4, 5, 4, 5, 4, 5, 6, 7])
        self.assertEqual(f.indices, [2, 3, 2, 3, 5, 5, 7, 7])
        self.assertEqual(initial_mask(f.rows[2][0], setup.width, setup.length), 14)
        self.assertEqual(choices, {0: 16, 2: -24, 36: 20, 41: 0, 7: -16})

    def test_opening_contest(self):
        c, _ = window(prepare(42), 0)
        branches = defaultdict(list)
        notes, steps, memory = [0] * 4, [0] * 4, [2, 0, 0, 0, 0, 0, -1]

        def record(line, value):
            branches[line[1]].append((value, line))

        result = melody(c, notes, steps, memory, endpoint=record)
        self.assertEqual((c.visits, c.rng.draws, c.leaves, c.rng.state), (51, 166, 117, 799739190))
        self.assertEqual((result, notes, steps), (120, [43, 47, 45, 43], [0, 2, -1, -1]))
        self.assertEqual(memory, [2, 0, 0, 0, 7, 0, -1])
        # Independent endpoint observations at 0x2b764 in the US pressing.
        self.assertEqual(
            [(pitch, len(values), max(values)[0]) for pitch, values in branches.items()],
            [
                (31, 13, 34),
                (35, 12, 52),
                (38, 23, 73),
                (42, 7, 104),
                (45, 7, 117),
                (47, 23, 120),
                (50, 21, 66),
                (55, 11, -10),
            ],
        )
        self.assertEqual(max(branches[45]), (117, (43, 45, 47, 48)))

    def test_voicing_displacement(self):
        # First voicing call. Only the second lane is active.
        empty = (99,) * 3
        p = Passage(
            width=4,
            key=7,
            minor=0,
            chords=(2, 7, 2),
            keys=(7,) * 3,
            registers=(48, 40, 32, 24),
            offsets=(0, 3, 0, 0),
            steps=(empty, (-99, 0, -4), empty, empty),
            second=(empty,) * 4,
            groups=((-1,) * 3, (0, -1, 1), (-1,) * 3, (-1,) * 3),
            opening=(0, 0),
            entries=(),
            distance_cost=8,
            doubling_cost=8,
            contour_weight=0,
            preserve=False,
            ascending=False,
        )
        rows = [[0] * 12 for _ in range(4)]
        rows[1][:4] = [42, -1, -1, -1]
        best, _, _ = voicing(p, rows, -17)
        self.assertEqual((best.calls, best.leaves, best.weakest), (4, 1, 1))
        self.assertEqual(best.scores, [-113, FAIL, FAIL])
        self.assertEqual(best.saved[0][1][::4], (42, 43, 38))
        self.assertEqual(snap(38, 0), (36, 2))

    def test_low_register_correction(self):
        # Seed 93, gigue, voicing call 494. The correction and membership
        # lookups disagree on pitches below the key root.
        self.assertEqual(diatonic(5, 2, 39, 0), 7)
        self.assertEqual(diatonic(17, 2, 39, 0), 21)

    def test_slots_and_ties(self):
        best = Best()
        for i, score in enumerate([8, 8, 6, 6, 10, 8]):
            best.consider(score, [[i]])
        self.assertEqual((best.scores, best.weakest), ([8, 8, 10], 0))
        self.assertEqual(best.saved, {0: ((0,),), 1: ((1,),), 2: ((4,),)})

    def test_tonic_cadence(self):
        # Synthetic two-edge graph. A held tonic cannot satisfy the dominant gate.
        graph = {0: (0, [(7, 20)]), 7: (1, [(0, 10)])}
        plan = Plan(
            home=0,
            end=2,
            goal=0,
            period=2,
            mask=3,
            flags=0,
            style=0,
            costs=(4, 4, 0, 0, 0, 0),
            fixed=(),
            vocabulary=(graph, {}),
            destinations=((), ()),
            pivots=((), ()),
            focus=1,
            callback=True,
        )
        state = State(
            chords=[0] * 3,
            keys=[0] * 3,
            edges=[0] * 3,
            grades=[0] * 4,
            floors=[FAIL] * 4,
            best=FAIL,
            winner=(),
            slot=0,
            values=[FAIL] * 9,
            options=[0] * 9,
            tags=[0] * 9,
            leaves=0,
            stop=False,
        )
        self.assertEqual(list(search(plan, state, 1, 0, True)), [20 + 10 - 128])
        self.assertEqual(state.winner[0], [0, 7, 0])
        self.assertEqual(state.leaves, 1)
        self.assertEqual(state.values[0], -98)
        self.assertEqual(state.values[8], FAIL)

    def test_chord_projection(self):
        scores, chords, keys = project([10, 10], [0, 7], [1, 2], [99] * 12, [98] * 12)
        self.assertEqual((scores[7], chords[7], keys[7]), (10, 0, 1))
        self.assertEqual((scores[2], chords[2], keys[2]), (10, 7, 2))
        self.assertEqual((scores[1], chords[1], keys[1]), (FAIL, 99, 98))

    def test_boundary_order(self):
        grades = boundary(
            chords=[0] * 12,
            base=[0] * 12,
            key=0,
            voice=1,
            elapsed=1,
            span=2,
            changed=False,
            flags=0,
            enabled=0,
            earlier=0,
            reference=2,
            match=16,
            fixed=36,
            sounding=[48, 36, 23, 0],
            doubling=8,
            scale=0,
        )
        self.assertEqual((grades[0], grades[4], grades[7], grades[11]), (83, 16, 0, FAIL - 115))

    def test_weights_and_mask_padding(self):
        rng = Stream(42)
        p = preferences(rng, 256, 3)
        self.assertEqual((rng.draws, p[2], p[4:6]), (8, 0, [-999, -16]))
        self.assertEqual(weight(0, 64, 0, 0, 256, p), -999)
        self.assertEqual(weight(0, 71, 0, 0, 256, p), -16)
        self.assertEqual(vertical(9, [59]), ((1, 0, 0), 2))
