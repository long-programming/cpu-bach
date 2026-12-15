import unittest

from research.counterpoint import Texture, arrange, intervals


class CounterpointTest(unittest.TestCase):
    def setUp(self):
        self.texture = Texture((0, 7, 0), (0,) * 3, (48, 40), 11)
        self.rows = [[48, 55, 0], [40, 0, 0]]

    def test_parent_score_counts(self):
        candidates = []
        self.assertTrue(
            arrange(self.texture, self.rows, lambda trial, minor: candidates.append(trial))
        )
        self.assertEqual(len(candidates), 4)
        self.assertEqual(candidates[0][0], (-54, -61))
        # The better second continuation alone would have picked the other parent.
        self.assertEqual([x[0][0] for x in candidates[2:]], [-15, -13])
        self.assertEqual(self.rows, [[48, 55, 52], [40, 43, 48]])

    def test_unreachable_fixed_pitch(self):
        self.rows[0][-1] = 64
        self.assertFalse(arrange(self.texture, self.rows))
        self.assertEqual(self.rows, [[48, 55, 64], [40, 43, 0]])

    def test_tritone(self):
        self.assertEqual(intervals(42, [36, 48]), (0, 3, 3))
