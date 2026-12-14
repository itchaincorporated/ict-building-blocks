import os, sys, unittest
from ict_blocks.fair_value_gap import fair_value_gaps, unfilled_slice


def K(rows):  # rows of (high, low, close)
    return [(i, h, l, c) for i, (h, l, c) in enumerate(rows)]


class T(unittest.TestCase):
    def test_bull_basic(self):
        g = fair_value_gaps(K([(10, 5, 9), (15, 9, 14), (20, 12, 19)]))
        self.assertEqual(len(g), 1)
        g = g[0]
        self.assertEqual((g["kind"], g["bottom"], g["top"], g["mid"], g["index"]), ("bull", 10, 12, 11, 1))
        self.assertEqual((g["confirmed_index"], g["time"]), (2, 1))

    def test_bear_basic(self):
        g = fair_value_gaps(K([(30, 25, 26), (26, 18, 19), (22, 15, 16)]))[0]
        self.assertEqual((g["kind"], g["bottom"], g["top"], g["mid"]), ("bear", 22, 25, 23.5))

    def test_exact_tie_is_no_gap(self):
        self.assertEqual(fair_value_gaps(K([(10, 5, 9), (15, 9, 14), (20, 10, 19)])), [])
        self.assertEqual(fair_value_gaps(K([(30, 25, 26), (26, 18, 19), (25, 15, 16)])), [])

    def test_no_min_size_one_tick(self):
        g = fair_value_gaps(K([(10, 5, 9), (15, 9, 14), (20, 10.25, 19)]), tick=0.25)
        self.assertEqual(len(g), 1)
        self.assertEqual(g[0]["top"] - g[0]["bottom"], 0.25)

    def test_tick_grid_float_noise_is_tie(self):
        self.assertEqual(fair_value_gaps(K([(10.1 + 0.2, 5, 9), (15, 9, 14), (20, 10.3, 19)]), tick=0.1), [])

    def test_overlapping_gaps_both_reported(self):
        rows = [(10, 5, 9), (15, 9, 14), (20, 12, 19), (30, 22, 29)]
        g = fair_value_gaps(K(rows))
        self.assertEqual([(x["index"], x["bottom"], x["top"]) for x in g], [(1, 10, 12), (2, 15, 22)])

    def fixture(self):
        # bull gap [10,12] formed by candles 0-2; later candles fill it
        return K([(10, 5, 9), (15, 9, 14), (20, 12, 19),
                  (21, 11, 20),   # 3: wick into zone (low 11), close 20 above
                  (20, 10, 15),   # 4: wick reaches far edge (10); close 15 still above
                  (16, 8, 9)])    # 5: close 9 below far edge

    def test_three_events_separate(self):
        cs = self.fixture(); g = fair_value_gaps(cs)[0]
        self.assertEqual(g["first_wick_in"]["index"], 3)
        self.assertEqual(g["wick_through"]["index"], 4)
        self.assertEqual(g["close_through"]["index"], 5)

    def test_candle3_cannot_fill_own_gap(self):
        g = fair_value_gaps(K([(10, 5, 9), (15, 9, 14), (20, 12, 19)]))[0]
        self.assertIsNone(g["first_wick_in"])

    def test_wick_in_requires_strict_entry(self):
        # candle 4 low exactly equals zone top: touches the edge, does not enter
        cs = K([(10, 5, 9), (15, 9, 14), (20, 12, 19), (21, 12, 20)])
        g = fair_value_gaps(cs)[0]
        self.assertIsNone(g["first_wick_in"])

    def test_unfilled_slice_wick_and_close(self):
        cs = self.fixture(); g = fair_value_gaps(cs)[0]
        self.assertEqual(unfilled_slice(g, cs, 2, "wick"), (10, 12))
        self.assertEqual(unfilled_slice(g, cs, 3, "wick"), (10, 11))
        self.assertIsNone(unfilled_slice(g, cs, 4, "wick"))
        self.assertEqual(unfilled_slice(g, cs, 4, "close"), (10, 12))
        self.assertIsNone(unfilled_slice(g, cs, 5, "close"))

    def test_unfilled_slice_bear(self):
        cs = K([(30, 25, 26), (26, 18, 19), (22, 15, 16), (23.5, 17, 20)])
        g = fair_value_gaps(cs)[0]
        self.assertEqual(unfilled_slice(g, cs, 3, "wick"), (23.5, 25))
        self.assertEqual(unfilled_slice(g, cs, 3, "close"), (22, 25))

    def test_bad_mode(self):
        cs = self.fixture(); g = fair_value_gaps(cs)[0]
        with self.assertRaises(ValueError):
            unfilled_slice(g, cs, 3, "body")

    def test_dict_candles(self):
        cs = [{"time": i, "high": h, "low": l, "close": c} for i, (h, l, c) in enumerate([(10, 5, 9), (15, 9, 14), (20, 12, 19)])]
        self.assertEqual(len(fair_value_gaps(cs)), 1)

    def test_time_gap_is_not_fvg(self):
        rows = [(10, 5, 9), (15, 9, 14), (20, 12, 19)]
        cs = [(0, *rows[0]), (60, *rows[1]), (3600, *rows[2])]   # gap between candle 2 and 3
        self.assertEqual(fair_value_gaps(cs, step=60), [])
        self.assertEqual(len(fair_value_gaps(cs)), 1)            # no step given: caller's responsibility
        cs = [(0, *rows[0]), (60, *rows[1]), (120, *rows[2])]
        self.assertEqual(len(fair_value_gaps(cs, step=60)), 1)

    # --- extension by a volume imbalance (trader's choice) ---
    WORKED = [(0, 100, 104, 99, 103), (1, 105, 113, 104.5, 112), (2, 114, 119, 109, 118)]   # (t, o, h, l, c)
    MIRROR = [(0, 100, 101, 96, 97), (1, 95, 95.5, 87, 88), (2, 86, 91, 81, 82)]

    def test_worked_example_bull(self):
        g = fair_value_gaps(self.WORKED, tick=0.25)[0]
        self.assertEqual((g["kind"], g["bottom"], g["top"], g["mid"]), ("bull", 103, 114, 108.5))
        self.assertEqual((g["core_bottom"], g["core_top"], g["core_mid"]), (104, 109, 106.5))
        self.assertEqual(((g["vi_12"]["bottom"], g["vi_12"]["top"]), (g["vi_23"]["bottom"], g["vi_23"]["top"])), ((103, 105), (112, 114)))

    def test_worked_example_bear_mirror(self):
        g = fair_value_gaps(self.MIRROR, tick=0.25)[0]
        self.assertEqual((g["kind"], g["bottom"], g["top"], g["mid"]), ("bear", 86, 97, 91.5))
        self.assertEqual((g["core_bottom"], g["core_top"]), (91, 96))

    def test_events_and_slice_use_combined_zone(self):
        cs = self.WORKED + [(3, 117, 117.5, 103.5, 116)]   # low 103.5: below core bottom 104, above combined 103
        g = fair_value_gaps(cs, tick=0.25)[0]
        self.assertEqual(g["first_wick_in"]["index"], 3)
        self.assertIsNone(g["wick_through"])
        self.assertEqual(unfilled_slice(g, cs, 3, "wick"), (103, 103.5))
        cs = self.WORKED + [(3, 110, 111, 102, 103), (4, 103, 104, 100, 102.75)]
        g = fair_value_gaps(cs, tick=0.25)[0]
        self.assertEqual((g["wick_through"]["index"], g["close_through"]["index"]), (3, 4))   # close 103 at edge is not through

    def test_one_side_only(self):
        cs = [(0, 100, 104, 99, 103), (1, 102, 113, 101, 112), (2, 114, 119, 109, 118)]   # bodies overlap at 1-2
        g = fair_value_gaps(cs)[0]
        self.assertEqual((g["bottom"], g["top"], g["vi_12"]), (104, 114, None))

    def test_opposite_direction_vi_does_not_extend(self):
        # bull wick FVG [104, 109]; bodies step DOWN from candle 1 to 2 (bearish VI 102-103.5): ignored
        cs = [(0, 104, 104, 99, 103.5), (1, 102, 113, 100, 101), (2, 109.5, 119, 109, 118)]
        g = fair_value_gaps(cs)[0]
        self.assertEqual((g["kind"], g["vi_12"]), ("bull", None))
        # the same-direction 2-3 VI [102, 109.5] still counts; the combined span is lowest bottom to highest top
        self.assertEqual((g["vi_23"]["bottom"], g["bottom"], g["top"]), (102, 102, 109.5))
        cs[1] = (1, 105, 113, 100, 106)   # no VI at either side now: bodies [103.5,104],[105,106]: bull 1-2 VI instead
        self.assertEqual(fair_value_gaps(cs)[0]["vi_12"]["kind"], "bull")
        cs = [(0, 104, 104, 99, 103.5), (1, 102, 113, 100, 101), (2, 101.5, 119, 109, 118)]  # 2-3 bodies overlap
        g = fair_value_gaps(cs)[0]
        self.assertEqual((g["vi_12"], g["vi_23"], g["bottom"], g["top"]), (None, None, 104, 109))   # bear 1-2 VI ignored

    def test_vi_alone_is_no_fvg(self):
        cs = [(0, 100, 106, 99, 103), (1, 105, 113, 104.5, 112), (2, 114, 119, 105, 118)]   # low3 105 < high1 106
        self.assertEqual(fair_value_gaps(cs), [])

    def test_no_opens_no_extension(self):
        g = fair_value_gaps([(t, h, l, c) for t, o, h, l, c in self.WORKED])[0]
        self.assertEqual((g["bottom"], g["top"], g["mid"], g["vi_12"], g["vi_23"]), (104, 109, 106.5, None, None))
        d = [{"time": t, "high": h, "low": l, "close": c} for t, o, h, l, c in self.WORKED]
        self.assertEqual((fair_value_gaps(d)[0]["bottom"], fair_value_gaps(d)[0]["top"]), (104, 109))
        d = [{"time": t, "open": o, "high": h, "low": l, "close": c} for t, o, h, l, c in self.WORKED]
        self.assertEqual((fair_value_gaps(d)[0]["bottom"], fair_value_gaps(d)[0]["top"]), (103, 114))

    def test_daily_time_gap_allowed(self):
        D = 86400
        cs = [(3 * D, *self.WORKED[0][1:]), (4 * D, *self.WORKED[1][1:]), (7 * D, *self.WORKED[2][1:])]   # Thu Fri Mon
        g = fair_value_gaps(cs, step=D)
        self.assertEqual([(x["bottom"], x["top"]) for x in g], [(103, 114)])   # FVG and its Fri->Mon VI both count
        cs = [(0, *self.WORKED[0][1:]), (60, *self.WORKED[1][1:]), (7200, *self.WORKED[2][1:])]
        self.assertEqual(fair_value_gaps(cs, step=60), [])                     # intraday break: no FVG

    # --- CME daily break allowed, weekend blocked ---
    def _et(self, *a):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        return int(datetime(*a, tzinfo=ZoneInfo("America/New_York")).timestamp())

    def test_daily_break_gap_allowed(self):
        rows = [(10, 5, 9), (15, 9, 14), (20, 12, 19)]
        cs = [(self._et(2026, 10, 28, 16, 50), *rows[0]), (self._et(2026, 10, 28, 16, 55), *rows[1]),
              (self._et(2026, 10, 28, 18, 0), *rows[2])]
        self.assertEqual(len(fair_value_gaps(cs, step=300)), 1)
        cs = [(self._et(2026, 10, 28, 16, 0), *rows[0]), (self._et(2026, 10, 28, 18, 0), *rows[1]),
              (self._et(2026, 10, 28, 19, 0), *rows[2])]
        self.assertEqual(len(fair_value_gaps(cs, step=3600)), 1)                # 1h across the break

    def test_weekend_gap_blocked(self):
        rows = [(10, 5, 9), (15, 9, 14), (20, 12, 19)]
        cs = [(self._et(2026, 10, 30, 16, 50), *rows[0]), (self._et(2026, 10, 30, 16, 55), *rows[1]),
              (self._et(2026, 11, 1, 18, 0), *rows[2])]
        self.assertEqual(fair_value_gaps(cs, step=300), [])

    def test_missing_bars_outside_the_break_blocked(self):
        rows = [(10, 5, 9), (15, 9, 14), (20, 12, 19)]
        cs = [(self._et(2026, 10, 28, 16, 45), *rows[0]), (self._et(2026, 10, 28, 16, 50), *rows[1]),
              (self._et(2026, 10, 28, 18, 0), *rows[2])]                     # 16:55 bar missing
        self.assertEqual(fair_value_gaps(cs, step=300), [])

    def test_too_few_candles(self):
        self.assertEqual(fair_value_gaps(K([(10, 5, 9), (15, 9, 14)])), [])


if __name__ == "__main__":
    unittest.main()
