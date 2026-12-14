import os, sys, unittest
from ict_blocks.suspension_block import suspension_blocks as SB


def K(rows):  # rows of (open, high, low, close)
    return [(i, *r) for i, r in enumerate(rows)]

PRE = (10, 11, 9, 10.5)        # body [10, 10.5]
BLK = (11, 13, 10, 12)         # body [11, 12]: VI [10.5, 11] below
EXT = (12.5, 14, 11.5, 13.5)   # body [12.5, 13.5]: VI [12, 12.5] above
UP = (13.5, 15, 13, 14.5)      # body [13.5, 14.5], touches EXT body: no VI, above the zone (low 13 > 12.5)


class T(unittest.TestCase):
    def test_bull_one_candle(self):
        s = SB(K([PRE, BLK, EXT, UP]))
        self.assertEqual(len(s), 1)
        s = s[0]
        self.assertEqual((s["kind"], s["first_index"], s["last_index"], s["exit_index"]), ("bull", 1, 1, 2))
        self.assertEqual((s["bottom"], s["top"], s["mid"]), (10.5, 12.5, 11.5))  # outer edges of both VIs
        self.assertEqual((s["state"], s["retests"]), ("active", []))

    def test_bear_mirror(self):
        rows = [(20, 21, 19, 19.5), (19, 20, 17, 18), (17.5, 18.5, 16, 16.5), (16.5, 17, 15, 15.5)]
        s = SB(K(rows))[0]   # VIs [19,19.5] and [17.5,18]
        self.assertEqual((s["kind"], s["bottom"], s["top"], s["mid"]), ("bear", 17.5, 19.5, 18.5))

    def test_opposite_vis_no_block(self):
        rows = [PRE, BLK, (10.5, 11.5, 9, 9.5)]  # body [9.5,10.5] below block body [11,12]: bear VI out
        self.assertEqual(SB(K(rows)), [])

    def test_multi_candle_block_and_max(self):
        self.assertEqual(len(SB(K([PRE, BLK, (11, 12, 10.5, 12), EXT]))), 1)          # block of 2
        rows = [PRE, BLK] + [(11, 12, 10.5, 12)] * 4 + [EXT]   # block of 5 candles, bodies [11,12]
        s = SB(K(rows))
        self.assertEqual([(x["first_index"], x["last_index"]) for x in s], [(1, 5)])
        rows6 = [PRE, BLK] + [(11, 12, 10.5, 12)] * 5 + [EXT]  # 6 candles: over the max
        self.assertEqual(SB(K(rows6)), [])
        self.assertEqual(len(SB(K(rows6), max_candles=6)), 1)

    def test_vi_inside_splits(self):
        # PRE | BLK | EXT | EXT2 : VIs at 1, 2, 3 (all bull) -> blocks (1..1) and (2..2), never (1..2)
        ext2 = (14, 15, 13, 14.5)   # body [14,14.5] above EXT body top 13.5: VI [13.5,14]
        s = SB(K([PRE, BLK, EXT, ext2]))
        self.assertEqual([(x["first_index"], x["last_index"]) for x in s], [(1, 1), (2, 2)])
        # a bear VI inside also splits: no bull block spanning it
        rows = [PRE, BLK, (10.5, 11, 9, 9.75), (12.5, 14, 9.5, 13.5)]
        self.assertEqual([x for x in SB(K(rows)) if x["kind"] == "bull"], [])

    def test_touching_bodies_no_vi(self):
        self.assertEqual(SB(K([(10, 11, 9, 11), BLK, EXT])), [])   # PRE body top 11 == BLK body bottom

    def test_time_gap_is_not_vi(self):
        cs = [(0, *PRE), (60, *BLK), (3600, *EXT)]
        self.assertEqual(SB(cs, step=60), [])
        self.assertEqual(len(SB([(0, *PRE), (60, *BLK), (120, *EXT)], step=60)), 1)

    def test_daily_sb_across_weekend(self):
        D = 86400
        cs = [(3 * D, *PRE), (4 * D, *BLK), (7 * D, *EXT)]   # Thu, Fri, Mon
        self.assertEqual(len(SB(cs, step=D)), 1)
        self.assertEqual(SB([(0, *PRE), (60, *BLK), (7200, *EXT)], step=60), [])

    def test_invalidation_close_strictly_beyond_far_side(self):
        base = [PRE, BLK, EXT]
        self.assertEqual(SB(K(base + [(12, 13, 9, 10.5)]))[0]["state"], "active")      # close AT zone low
        self.assertEqual(SB(K(base + [(12, 13, 9, 11)]))[0]["state"], "active")        # wick through
        s = SB(K(base + [(12, 13, 9, 10.25), (10, 13, 9, 12)]))[0]
        self.assertEqual((s["state"], s["invalidated_index"]), ("invalidated", 3))
        self.assertEqual([r["index"] for r in s["retests"]], [3])                       # touch on invalidating candle

    def test_bear_invalidation(self):
        rows = [(20, 21, 19, 19.5), (19, 20, 17, 18), (17.5, 18.5, 16, 16.5), (17, 20, 16, 19.75)]
        s = SB(K(rows))[0]
        self.assertEqual((s["state"], s["invalidated_index"]), ("invalidated", 3))

    def test_retests_runs_and_near_edge(self):
        rows = [PRE, BLK, EXT,
                (13, 13.5, 12.5, 13),       # 3: low == zone top 12.5: near-edge touch, not a retest
                (13, 13.5, 12.25, 13),      # 4: enters -> retest
                (13, 13.5, 12, 13),         # 5: still in (same run)
                (13.5, 14, 13, 13.75),      # 6: out
                (13.5, 14, 11, 13)]         # 7: enters -> retest
        s = SB(K(rows))[0]
        self.assertEqual([r["index"] for r in s["retests"]], [4, 7])

    def test_no_expiry(self):
        s = SB(K([PRE, BLK, EXT] + [UP] * 1000 + [(14, 14, 9, 10)]))
        s = [x for x in s if x["exit_index"] == 2][0]
        self.assertEqual((s["state"], s["invalidated_index"]), ("invalidated", 1003))

    def test_lower_vi_must_be_below_upper_vi(self):
        # bodies step up into the block, the block falls back, then a small step up out that sits BELOW the entry VI
        rows = [(20, 21, 19, 20.5), (21, 22, 15, 15.5), (16, 17, 14.5, 16.5)]  # entry VI [20.5,21], exit VI [15.5,16]
        self.assertEqual(SB(K(rows)), [])

    def test_dict_candles(self):
        cs = [{"time": i, "open": o, "high": h, "low": l, "close": c} for i, (o, h, l, c) in enumerate([PRE, BLK, EXT])]
        self.assertEqual(len(SB(cs)), 1)


if __name__ == "__main__":
    unittest.main()
