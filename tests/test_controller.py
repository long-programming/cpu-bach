import unittest
from collections import defaultdict
from types import SimpleNamespace

from research.controller import choose_coda, extended_coda
from research.section import Section, Task, schedule


class DirectorTest(unittest.TestCase):
    def test_coda_thresholds(self):
        self.assertEqual([choose_coda(i, 60) for i in range(6)], list(range(6)))
        self.assertEqual([choose_coda(i, 65) for i in range(6)], [0, 1, 2, 3, 4, 4])
        self.assertEqual([choose_coda(i, 66) for i in range(6)], [0, 1, 4, 3, 4, 4])

    def test_extended_coda_changes_the_weight_twice(self):
        s = SimpleNamespace(
            key=7,
            at=172,
            subject_length=8,
            period=2,
            preference=4,
            chords=defaultdict(int),
            marks=defaultdict(int),
            labels={},
        )
        calls, pedals = [], []

        def section(key, goal, n, *voices):
            calls.append((s.at, s.preference, goal))
            s.at += n

        s.section = section
        s.pedal = lambda *args: pedals.append(args)
        extended_coda(s, 7, 0)
        self.assertEqual(s.at, 192)
        self.assertEqual(
            calls,
            [
                (172, 4, 7),
                (180, 2, 7),
                (182, 4, 118),
                (184, 8, 7),
                (188, 8, 34),
                (190, 8, 0),
            ],
        )
        self.assertEqual(pedals, [(3, 180, 4, 14), (3, 184, 3, 13)])

    def test_three_voices_leave_lane_two_free(self):
        item = Section.make(7, -1, 2, -1, 13, 2, 2)
        self.assertEqual(item.start, 0)
        self.assertEqual(item.voices, (13, 2, -1, 2, -1, -1, -1, -1))
        self.assertEqual(
            list(schedule(item.voices)),
            [Task("line", 3, 2), Task("accompany", 1, 2), Task("line", 0, 13)],
        )

    def test_four_passes_and_packed_borrow(self):
        tasks = list(schedule((1, -1040, 32, 14, 18, -1, 0, 15)))
        self.assertEqual(
            tasks,
            [
                Task("theme", 4, 18),
                Task("borrow", 1, -1040),
                Task("lead", 2, 32),
                Task("accompany", 7, 15),
                Task("line", 6, 0),
                Task("line", 3, 14),
                Task("accompany", 0, 1),
            ],
        )
        self.assertEqual(tasks[1].source, (1, 0, 4))

    def test_extension_does_not_schedule_individual_voices(self):
        s = Section.make(7, 0, 2, 18, 80, 13, 16, 14)
        self.assertEqual(list(schedule(s.voices)), [Task("extend", 0, 80)])
