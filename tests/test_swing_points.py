import os, sys, unittest
from ict_blocks.swing_points import swing_highs, swing_lows


def C(highs, lows=None):
    lows = lows or [h - 10 for h in highs]
    return [(i, h, l) for i, (h, l) in enumerate(zip(highs, lows))]


class T(unittest.TestCase):
    def test_basic_high(self):
        s = swing_highs(C([10, 12, 11]))
        self.assertEqual([x["index"] for x in s], [1])

    def test_basic_low(self):
        s = swing_lows(C([20, 20, 20], [5, 3, 4]))
        self.assertEqual([x["index"] for x in s], [1])

    def test_strict_not_equal_neighbours_alone(self):
        # 10,12,12,11 -> run of two equal highs collapses, timestamp = first (idx 1)
        s = swing_highs(C([10, 12, 12, 11]))
        self.assertEqual([(x["index"], x["run_len"]) for x in s], [(1, 2)])
        self.assertEqual(s[0]["confirmed_index"], 3)

    def test_run_of_three(self):
        s = swing_highs(C([10, 12, 12, 12, 11]))
        self.assertEqual([(x["index"], x["run_len"]) for x in s], [(1, 3)])

    def test_run_then_higher_is_not_swing(self):
        self.assertEqual(swing_highs(C([10, 12, 12, 13])), [])

    def test_equal_separated_by_lower_both_swings(self):
        # 10,12,11,12,10 -> idx1 and idx3 are both swing highs sharing idx2
        s = swing_highs(C([10, 12, 11, 12, 10]))
        self.assertEqual([x["index"] for x in s], [1, 3])

    def test_equal_lows_collapse(self):
        s = swing_lows(C([20] * 5, [5, 3, 3, 3, 4]))
        self.assertEqual([(x["index"], x["run_len"]) for x in s], [(1, 3)])

    def test_edges_not_swings(self):
        self.assertEqual(swing_highs(C([15, 12, 11])), [])
        self.assertEqual(swing_highs(C([10, 11, 15])), [])

    def test_highs_and_lows_collapse_independently(self):
        # highs equal at idx1,2 but lows differ: swing high still collapses, lows unaffected
        cs = [(0, 10, 5), (1, 12, 6), (2, 12, 4), (3, 11, 5)]
        self.assertEqual([x["index"] for x in swing_highs(cs)], [1])
        self.assertEqual([x["index"] for x in swing_lows(cs)], [2])

    def test_tick_grid_float_noise(self):
        cs = [(0, 100.0, 90), (1, 100.25, 90), (2, 100.25 + 1e-12, 90), (3, 100.0, 90)]
        self.assertEqual([x["run_len"] for x in swing_highs(cs, tick=0.25)], [2])

    def test_empty_and_short(self):
        self.assertEqual(swing_highs([]), [])
        self.assertEqual(swing_highs(C([1, 2])), [])


if __name__ == "__main__":
    unittest.main()
