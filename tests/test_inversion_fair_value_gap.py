import os, sys, unittest
from ict_blocks.inversion_fair_value_gap import inversion_fair_value_gaps as IF


def K(rows):  # rows of (high, low, close)
    return [(i, h, l, c) for i, (h, l, c) in enumerate(rows)]

BULL = [(10, 5, 9), (15, 9, 14), (20, 12, 19)]      # bull FVG [10,12], candle 3 high 20
BEAR = [(30, 25, 26), (26, 18, 19), (22, 15, 16)]   # bear FVG [22,25], candle 3 low 15
FLAT = (9, 8, 8.5)                                   # below a [10,12] zone, never touches it


class T(unittest.TestCase):
    def test_close_inverts_wick_does_not(self):
        self.assertEqual(IF(K(BULL + [(19, 9, 10)])), [])          # wick through, close AT the edge
        self.assertEqual(IF(K(BULL + [(19, 9, 11)])), [])          # wick through, close inside
        r = IF(K(BULL + [(19, 8, 9.5)]))
        self.assertEqual(len(r), 1)
        r = r[0]
        self.assertEqual((r["kind"], r["bottom"], r["top"], r["mid"], r["inversion_index"]), ("bear", 10, 12, 11, 3))
        self.assertEqual((r["state"], r["invalidation_level"], r["retests"]), ("active", 20, []))

    def test_30_limit_edge(self):
        hold = (19, 13, 18)  # above the zone, no fill
        self.assertEqual(IF(K(BULL + [hold] * 29 + [(14, 8, 9)]))[0]["inversion_index"], 32)  # candle 4+29 = 30th
        self.assertEqual(IF(K(BULL + [hold] * 30 + [(14, 8, 9)])), [])                       # 31st: too late
        self.assertEqual(len(IF(K(BULL + [hold] * 30 + [(14, 8, 9)]), max_invert=31)), 1)

    def test_partial_fill_then_invert(self):
        r = IF(K(BULL + [(19, 11, 18), (18, 10.5, 17), (17, 8, 9)]))[0]
        self.assertEqual((r["bottom"], r["top"], r["inversion_index"]), (10, 12, 5))  # zone unchanged

    def test_time_gap_close_counts(self):
        cs = [(0, *BULL[0]), (60, *BULL[1]), (120, *BULL[2]), (99999, 14, 8, 9)]
        self.assertEqual(IF(cs, step=60)[0]["inversion_index"], 3)

    def test_near_edge_touch_not_retest(self):
        r = IF(K(BULL + [(11, 8, 9), (10, 8, 9), (10.25, 8, 9)]), tick=0.25)[0]
        self.assertEqual([x["index"] for x in r["retests"]], [5])  # high == 10 is no entry; 10.25 enters

    def test_run_is_one_retest(self):
        rows = BULL + [(11, 8, 9), (11, 9, 10.5), (11.5, 9, 11), (11, 9, 10.5), FLAT, (10.5, 8, 9)]
        r = IF(K(rows))[0]
        self.assertEqual([x["index"] for x in r["retests"]], [4, 8])

    def test_invalidation_level_span_c3_to_inversion(self):
        rows = BULL + [(25, 13, 18), (24, 8, 9)]  # candle 4 high 25 > candle 3 high 20; inversion candle high 24
        r = IF(K(rows + [(24.5, 9, 10)]))[0]
        self.assertEqual((r["invalidation_level"], r["state"]), (25, "active"))
        r = IF(K(rows + [(25, 9, 10), (25.25, 9, 10)]), tick=0.25)[0]  # equal is not strictly above
        self.assertEqual((r["state"], r["invalidated_index"]), ("invalidated", 6))
        self.assertEqual([x["index"] for x in r["retests"]], [5])       # same-candle touch still counts, run of 2
        r = IF(K(BULL + [(19, 8, 9), FLAT, (30, 9, 10), (11, 8, 9)]))[0]  # touch on the invalidating candle; nothing after
        self.assertEqual((r["invalidated_index"], [x["index"] for x in r["retests"]]), (5, [5]))
        self.assertEqual(len(r["retests"]), 1)

    def test_invalidation_span_includes_candle3_only_start(self):
        rows = [(10, 5, 9), (15, 9, 14), (30, 12, 19)] + [(14, 8, 9)]   # candle 2 high 15 not used; c3 high 30
        self.assertEqual(IF(K(rows))[0]["invalidation_level"], 30)

    def test_expiry_kept_not_dropped(self):
        base = BULL + [(19, 8, 9)]                                              # inversion at index 3
        r = IF(K(base + [FLAT] * 120))                                          # used up the lookback: kept, 'expired'
        self.assertEqual(len(r), 1)
        self.assertEqual((r[0]["state"], r[0]["expired_index"], r[0]["expired_time"], r[0]["invalidated_index"]),
                         ("expired", 123, 123, None))
        r = IF(K(base + [FLAT] * 119 + [(21, 8, 9)]))[0]                        # 120th still in
        self.assertEqual((r["state"], r["invalidated_index"], r["expired_index"]), ("invalidated", 123, None))
        r = IF(K(base + [FLAT] * 120 + [(21, 8, 9)]))[0]                        # invalidation after expiry: not recorded
        self.assertEqual((r["state"], r["expired_index"], r["invalidated_index"]), ("expired", 123, None))
        r = IF(K(base + [FLAT] * 119))[0]                                       # data ends inside lookback
        self.assertEqual((r["state"], r["expired_index"]), ("active", None))
        r = IF(K(base + [FLAT] * 5), lookback=5)[0]
        self.assertEqual((r["state"], r["expired_index"]), ("expired", 8))
        r = IF(K(base + [FLAT] * 4 + [(11, 8, 9), FLAT, (11, 8, 9)]), lookback=5)[0]  # retest after expiry: not recorded
        self.assertEqual(([x["index"] for x in r["retests"]], r["state"]), ([8], "expired"))

    def test_existence_is_causal(self):
        # whether an IFVG is reported at its inversion candle must not depend on later candles
        base = BULL + [(19, 8, 9)]
        for tail in ([], [FLAT] * 50, [FLAT] * 120, [FLAT] * 300, [FLAT] * 60 + [(21, 8, 9)]):
            r = IF(K(base + tail))
            self.assertEqual([x["inversion_index"] for x in r], [3])

    def test_bullish_mirror(self):
        rows = BEAR + [(27, 18, 26), (24, 14, 20), (25, 21, 23), (26, 23, 24), (24, 14.5, 20)]
        r = IF(K(rows))[0]
        self.assertEqual((r["kind"], r["bottom"], r["top"], r["mid"], r["inversion_index"]), ("bull", 22, 25, 23.5, 3))
        self.assertEqual(r["invalidation_level"], 15)
        self.assertEqual([x["index"] for x in r["retests"]], [4])   # 4,5,6 one run (low 14<25 ... 23<25)
        self.assertEqual((r["state"], r["invalidated_index"]), ("invalidated", 4))

    def test_bullish_mirror_retests(self):
        rows = BEAR + [(27, 18, 26), (30, 24, 28), (30, 25, 29), (30, 24.5, 29), (30, 14, 20)]
        r = IF(K(rows))[0]
        self.assertEqual([x["index"] for x in r["retests"]], [4, 6])   # low 25 == top: no entry
        self.assertEqual((r["state"], r["invalidated_index"]), ("invalidated", 7))
        self.assertEqual([x["index"] for x in r["retests"]][-1], 6)    # run 6-7 counted once

    def test_combined_zone_for_inversion_and_retests(self):
        W = [(0, 100, 104, 99, 103), (1, 105, 113, 104.5, 112), (2, 114, 119, 109, 118)]   # combined zone [103, 114]
        self.assertEqual(IF(W + [(3, 110, 111, 103, 103.5)], tick=0.25), [])               # below core 104, not 103
        r = IF(W + [(3, 110, 111, 102, 102.75), (4, 101, 103, 100, 101), (5, 101, 103.25, 100, 101)], tick=0.25)[0]
        self.assertEqual((r["kind"], r["bottom"], r["top"], r["mid"], r["inversion_index"]), ("bear", 103, 114, 108.5, 3))
        self.assertEqual([x["index"] for x in r["retests"]], [5])   # high 103 touches edge; 103.25 enters (below core 104)
        r4 = IF([(t, h, l, c) for t, o, h, l, c in W] + [(3, 111, 103, 103.5)], tick=0.25)   # no opens: core zone
        self.assertEqual((r4[0]["bottom"], r4[0]["top"]), (104, 109))

    def test_dict_candles(self):
        cs = [{"time": i, "high": h, "low": l, "close": c} for i, (h, l, c) in enumerate(BULL + [(19, 8, 9)])]
        self.assertEqual(len(IF(cs)), 1)


if __name__ == "__main__":
    unittest.main()
