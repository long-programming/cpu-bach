"""Seed-only checks for first phrases and the opening-subject review."""

import unittest

from partita import midi
from research.opening import score
from research.review import minor_line, paired, retry
from research.short_subject import attempts
from research.subject import compose


class Subject(unittest.TestCase):
    def test_two_windows(self):
        f, d = compose(42)
        self.assertEqual([x.grade for x in d], [120, 134])
        self.assertEqual(f.chords, [7, 7, 0])
        self.assertEqual(f.grid[1], [0, 43, 47, 45, 43, 42, 40, 38, 36])
        music = score(f, f.grid[1])
        self.assertEqual([x.pitch for x in music.notes], [67, 71, 69, 67, 66, 64, 62, 60])
        self.assertEqual((music.notes[0].start, music.total), (6, 54))
        self.assertTrue(midi.encode(music, 90, [6] * 4).startswith(b"MThd"))

    def test_patterned_subject(self):
        drafts = list(attempts(42))
        self.assertEqual([x.penalty for x in drafts], [2, 101, 102, 100, 1, 1, 4, 3, 102, 1])
        self.assertTrue(drafts[-1].accepted)
        self.assertEqual(drafts[-1].line[::4], (0, 38, 36, 31, 30, 33, 38, 42, 43))
        self.assertEqual(drafts[0].line[24], 33)

    def test_imitation_changes_the_source(self):
        # The third draft raises F to F sharp when the source is reused.
        draft = list(attempts(13))[2]
        self.assertEqual(draft.line[3:6], (42, 44, 45))
        self.assertEqual(draft.state, 1802271021)

    def test_empty_path_then_new_entry(self):
        draft = next(attempts(1125))
        self.assertEqual(draft.proposal.rhythms[4:6], (1, 0))
        self.assertEqual(draft.line[16:25], (45, -1, -1, -1, 0, 0, 0, 0, 43))
        self.assertEqual(draft.state, 358543080)

    def test_patterned_subject_after_silent_window(self):
        draft = list(attempts(2115))[8]
        self.assertEqual(draft.line[13:25], (0,) * 12)
        self.assertEqual((draft.penalty, draft.state), (101, 2671194240))

    def test_six_unit_start(self):
        f, d = compose(2)
        self.assertEqual((f.goal, f.span, f.voice), (7, 4, 0))
        self.assertEqual([x.grade for x in d], [27, 160, 267, 320])
        self.assertEqual(f.chords, [0, 0, 41, 34, 7])

    def test_retry_threshold(self):
        self.assertTrue(retry(1, 6, 8, True))
        self.assertFalse(retry(1, 7, 8, True))
        self.assertTrue(retry(2, 10, 8, True))
        self.assertFalse(retry(2, 31, 4, True))

    def test_short_subject(self):
        a = list(attempts(34))
        self.assertEqual([x.penalty for x in a], [1, 104, 1, 101, 99, 2, 102, 101, 0])
        self.assertTrue(paired(a[5].proposal))
        self.assertEqual(a[5].proposal.line[6], 37)
        self.assertEqual(minor_line(a[5].proposal)[6], 36)
        self.assertTrue(a[-1].accepted)
        self.assertEqual(
            a[-1].line, (38, -1, 41, 45, 43, -1, 41, -1, 43, -1, 34, 38, 40, -1, 33, 37, 38)
        )

    def test_failed_window(self):
        f, d = compose(63)
        self.assertFalse(d[-1].accepted)
        a = list(attempts(63))
        self.assertEqual(a[0].state, f.rng.state)
        self.assertEqual(a[0].line, ())
        self.assertEqual(len(a), 23)
        self.assertTrue(a[-1].accepted)

    def test_compound_meter(self):
        a = list(attempts(20))
        self.assertEqual(len(a), 35)
        self.assertEqual(a[-1].penalty, 2)
        self.assertEqual(len(a[-1].line), 25)

    def test_six_unit_subject(self):
        a = list(attempts(2))
        self.assertEqual(len(a), 1)
        self.assertEqual(a[0].proposal.chords, (0, 0, 41, 34, 7, 71, 0))
        self.assertEqual(a[0].line[-9:], (55, -1, 50, 43, 47, -1, -1, 50, 48))

    def test_retry_can_keep_a_gap(self):
        a = list(attempts(1090))
        self.assertEqual(len(a), 11)
        self.assertTrue(a[-1].accepted and a[-1].recovered)
        self.assertEqual(a[-1].penalty, 1)
        self.assertEqual(a[-1].line[12:18], (50, 0, 0, 0, 0, 45))

    def test_failed_prefix_retains_previous_harmony_mapping(self):
        a = list(attempts(123))
        self.assertTrue(a[1].recovered)
        self.assertEqual(a[1].proposal.chords, (41, 34, 41, -1, 4, 68, 41))
        self.assertEqual(a[1].penalty, 102)
