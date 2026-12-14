import os, sys, unittest
from ict_blocks.failure_swing_htf import failure_swings_htf as fh, reached_levels
from tests.test_order_block_2016 import C, ts, D
from tests.test_generalized_failure_swing import BASE, mirror, case, of, with_gap

# BASE: A = 1 (high 110), L = 3 (low 100), B = 5 (high 107 >= midpoint 105), gap confirms at 8.
TOUCH = {"D": [D(low=0, high=110)]}


def bear(rows=None, htf=TOUCH, start=None, **kw):
    cs = C(start, rows or BASE) if start is not None else case(rows)
    return [of(x, "bear") for x in fh(cs, htf, tick=0.25, **kw)]


class FailureSwingHTF(unittest.TestCase):
    def test_touch_counts(self):
        bl, un = bear()
        self.assertEqual([(r["a"], r["l"], r["b"], r["confirm"]) for r in bl], [(1, 3, 5, 8)])
        self.assertEqual((bl[0]["levels"][0]["price"], bl[0]["midpoint"], bl[0]["session"]), (110, 105, "RTH"))
        self.assertFalse(un)

    def test_trade_through_counts(self):
        self.assertEqual(len(bear(htf={"D": [D(low=0, high=109)]})[0]), 1)

    def test_not_reached_no_pattern(self):
        self.assertEqual(bear(htf={"D": [D(low=0, high=110.25)]}), [[], []])

    def test_tick_noise_is_a_touch(self):
        self.assertEqual(len(bear(htf={"D": [D(low=0, high=110 + 1e-9)]})[0]), 1)

    def test_bullish_mirror(self):
        bl, un = fh(C(ts(10), mirror(BASE)), {"D": [D(low=190, high=1000)]}, tick=0.25)
        bl = of(bl, "bull")
        self.assertEqual([(r["a"], r["b"], r["confirm"], r["bottom"], r["top"]) for r in bl], [(1, 5, 8, 193, 200)])

    def test_weekly_level(self):
        self.assertEqual(len(bear(htf={"W": [D(low=0, high=110)]})[0]), 1)

    def test_earlier_rth_trade_through_consumes(self):
        prior = [(ts(9, 45), 111, 108)]                   # RTH, strictly above 110
        self.assertEqual(bear(prior_bars=prior), [[], []])

    def test_earlier_rth_touch_does_not_consume(self):
        prior = [(ts(9, 45), 110, 108)]
        self.assertEqual(len(bear(prior_bars=prior)[0]), 1)

    def test_earlier_eth_through_does_not_consume_for_rth(self):
        prior = [(ts(9, 15), 111, 108)]                   # ETH
        self.assertEqual(len(bear(prior_bars=prior)[0]), 1)

    def test_earlier_eth_through_consumes_for_eth(self):
        prior = [(ts(1, 45), 111, 108)]
        bl, un = bear(start=ts(2), prior_bars=prior)
        self.assertEqual((bl, un), ([], []))

    def test_eth_A_session_label(self):
        bl, _ = bear(start=ts(2))
        self.assertEqual([r["session"] for r in bl], ["ETH"])

    def test_level_from_unfinished_candle_not_used(self):
        self.assertEqual(bear(htf={"D": [D(low=0, high=110, end=ts(10, 30))]}), [[], []])   # ends after A opens

    def test_daily_lookback_20(self):
        days = [D(low=0, high=110 if i == 0 else 1000, end=ts(17, 0, 1) + i * 86400 // 2,
                  time=ts(17, 0, 1) + i * 86400 // 2 - 43200) for i in range(21)]
        self.assertEqual(bear(htf={"D": days}), [[], []])       # level is the 21st-last: too old
        self.assertEqual(len(bear(htf={"D": days[1:] + [days[0] | dict(end=ts(17, 0, 22), time=ts(17, 0, 21))]})[0]), 1)

    def test_midpoint_equal_passes(self):
        rows = list(BASE); rows[5] = (103, 105, 102, 104); rows[6] = (104, 104.5, 101, 102)
        self.assertEqual(len(bear(rows)[0]), 1)

    def test_below_midpoint_fails(self):
        rows = list(BASE); rows[5] = (103, 104.75, 102, 104); rows[6] = (104, 104.5, 101, 102)
        self.assertEqual(bear(rows), [[], []])

    def test_midpoint_between_ticks(self):
        rows = list(BASE); rows[3] = (105, 106, 100.25, 101)       # mid = 105.125
        rows[5] = (103, 105, 102, 104); rows[6] = (104, 104.5, 101, 102)
        self.assertEqual(bear(rows), [[], []])
        rows[5] = (103, 105.25, 102, 104)
        self.assertEqual(len(bear(rows)[0]), 1)

    def test_equal_high_B_passes(self):
        rows = list(BASE); rows[5] = (103, 110, 102, 104)
        self.assertEqual(len(bear(rows)[0]), 1)

    def test_higher_high_B_fails(self):
        rows = list(BASE); rows[5] = (103, 111, 102, 104)
        self.assertFalse([r for r in bear(rows)[0] + bear(rows)[1] if r["a"] == 1])

    def test_no_displacement_is_unconfirmed(self):
        rows = list(BASE); rows[8] = (97, 101, 95, 96)
        bl, un = bear(rows)
        self.assertEqual((bl, [(r["a"], r["confirm"], r["levels"][0]["price"]) for r in un]), ([], [(1, None, 110)]))

    def _gap_case(self, name, ok):
        rows = with_gap(name)
        bl, un = bear(rows)
        mb, mu = [of(x, "bull") for x in fh(C(ts(10), mirror(rows)), {"D": [D(low=190, high=1000)]}, tick=0.25)]
        for b_, u_ in ((bl, un), (mb, mu)):
            self.assertEqual(([r["confirm"] for r in b_], len(u_)), ([8], 0) if ok else ([], 1))

    def test_gap_containing_L_confirms(self):
        self._gap_case("contains", True)

    def test_gap_entirely_below_L_does_not_confirm(self):
        self._gap_case("below", False)

    def test_gap_entirely_above_L_does_not_confirm(self):
        self._gap_case("above", False)

    def test_gap_top_exactly_at_L_counts(self):
        self._gap_case("top_at_L", True)

    def test_gap_bottom_exactly_at_L_counts(self):
        self._gap_case("bottom_at_L", True)

    def test_vi_extended_zone_containing_L_counts(self):
        self._gap_case("vi", True)

    def test_60_cap(self):
        cs = case(fill=54)
        bl, un = [of(x, "bear") for x in fh(cs, TOUCH, tick=0.25)]
        self.assertFalse(bl); self.assertEqual(len(un), 1)

    def test_reached_levels_helper(self):
        lv = reached_levels(case(), TOUCH, 1, "bear", tick=0.25)
        self.assertEqual([(x["side"], x["price"], x["tf"]) for x in lv], [("high", 110, "D")])
        self.assertEqual(reached_levels(case(), TOUCH, 2, "bear", tick=0.25), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
