import os, sys, unittest
from ict_blocks.premium_discount import dealing_range, classify

def C(rows):  # rows of (high, low)
    return [(i * 60, h, l) for i, (h, l) in enumerate(rows)]

# highs: swing at idx 2 (20) and idx 6 (30); lows: swing at idx 4 (5) and idx 8 (8)
ROWS = [(10, 9), (15, 12), (20, 14), (16, 10), (12, 5), (18, 9), (30, 20), (22, 12), (15, 8), (14, 11), (13, 12)]

class Range(unittest.TestCase):
    def test_extreme_pair(self):
        r = dealing_range(C(ROWS), lookback=len(ROWS))
        self.assertEqual((r["high"], r["low"], r["eq"]), (30, 5, 17.5))

    def test_most_recent_pair(self):
        r = dealing_range(C(ROWS))
        self.assertEqual((r["high"], r["low"]), (30, 8))     # latest swing high idx 6, latest swing low idx 8
        self.assertEqual(r["eq"], 19)

    def test_lookback_excludes_old_swings(self):
        r = dealing_range(C(ROWS), lookback=5)               # candles 6..10: swing high 30 (idx 6) and low 8 (idx 8)
        self.assertEqual((r["high"], r["low"]), (30, 8))
        r = dealing_range(C(ROWS), lookback=4)               # candles 7..10: only the low at idx 8
        self.assertIsNone(r)

    def test_last_candle_is_never_a_swing_and_unconfirmed_swing_is_ignored(self):
        rows = ROWS + [(40, 30)]                             # a new high candle at the end: not a swing yet
        r = dealing_range(C(rows), lookback=len(rows))
        self.assertEqual(r["high"], 30)

    def test_none_without_both_swings(self):
        self.assertIsNone(dealing_range(C([(1, 1), (2, 2), (3, 3)]), lookback=3))
        self.assertIsNone(dealing_range([]))

    def test_tie_goes_to_earliest(self):
        rows = [(10, 9), (20, 14), (12, 10), (20, 11), (10, 5), (11, 8), (9, 6)]
        r = dealing_range(C(rows), lookback=7)
        self.assertEqual(r["high_swing"]["index"], 1)

class Classify(unittest.TestCase):
    rng = dict(high=30, low=5, eq=17.5)
    def test_premium_discount_eq(self):
        self.assertEqual(classify(20, self.rng)[0], "premium")
        self.assertEqual(classify(10, self.rng)[0], "discount")
        self.assertEqual(classify(17.5, self.rng), ("eq", 0.0))

    def test_depth(self):
        self.assertAlmostEqual(classify(30, self.rng)[1], 1.0)
        self.assertAlmostEqual(classify(5, self.rng)[1], 1.0)
        self.assertAlmostEqual(classify(23.75, self.rng)[1], 0.5)

    def test_beyond_range(self):
        k, d = classify(1, self.rng)
        self.assertEqual(k, "discount"); self.assertGreater(d, 1)
        k, d = classify(35, self.rng)
        self.assertEqual(k, "premium"); self.assertGreater(d, 1)

    def test_tick_grid(self):
        r = dict(high=30, low=5, eq=17.5)
        self.assertEqual(classify(17.5 + 1e-9, r, tick=0.25)[0], "eq")

if __name__ == "__main__":
    unittest.main()
