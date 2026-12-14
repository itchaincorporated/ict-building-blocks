import os, sys, unittest
from ict_blocks.generalized_breaker import generalized_breakers as gb, DEFAULT_MAX_CONFIRM
from tests.test_order_block_2016 import C, ts

# 1 = step-1 swing low (98); 3 = breaker swing high (range 102-108); 4 confirms it; 5 = leg (low 97 < 98);
# bullish gap c1=5, c2=6, c3=7: zone 106-108.5 (candle 5 high 106, candle 7 low 108.5) contains the breaker high 108.
# Inclusive size from the step-1 candle through the confirmation candle is 7 - 1 + 1 = 7.
R0 = (102, 103, 101, 102)
SL = (101, 102, 98, 100)
R2 = (100, 104, 99, 103)
BRK = (103, 108, 102, 104)
R4 = (104, 105, 99, 100)
LEG = (100, 106, 97, 98)
G2 = (98, 110, 97, 109)
G3 = (109, 112, 108.5, 111)
BASE = [R0, SL, R2, BRK, R4, LEG, G2, G3]
FILL = (100, 101, 99.5, 100)   # inside the leg's range: no swings that matter, no gaps


def mirror(rows):
    return [(300 - o, 300 - l, 300 - h, 300 - c) for o, h, l, c in rows]


def case(rows=None, fill=0):
    rows = list(rows or BASE)
    if fill:
        rows = rows[:6] + [FILL] * fill + rows[6:]
    return C(ts(10), rows)


def bulls(res):
    return [r for r in res if r["kind"] == "bull"]


def bears(res):
    return [r for r in res if r["kind"] == "bear"]


class GeneralizedBreaker(unittest.TestCase):
    def test_default_cap_is_60(self):
        self.assertEqual(DEFAULT_MAX_CONFIRM, 60)   # the trader's choice

    def test_basic_bullish(self):
        bl, un = gb(case(), tick=0.25)
        bl = bulls(bl)
        self.assertEqual(len(bl), 1)
        b = bl[0]
        self.assertEqual((b["candle"], b["prior_swing"]["index"], b["leg"], b["confirm"]), (3, 1, 5, 7))
        self.assertEqual((b["bottom"], b["top"], b["mean_threshold"]), (102, 108, 105))
        self.assertEqual((b["gap"]["index"], b["gap"]["core_bottom"], b["gap"]["core_top"]), (6, 106, 108.5))
        self.assertFalse(bulls(un))

    def test_basic_bearish_mirror(self):
        bl, un = gb(C(ts(10), mirror(BASE)), tick=0.25)
        bl = bears(bl)
        self.assertEqual(len(bl), 1)
        b = bl[0]
        self.assertEqual((b["candle"], b["prior_swing"]["index"], b["leg"], b["confirm"]), (3, 1, 5, 7))
        self.assertEqual((b["bottom"], b["top"]), (192, 198))
        self.assertFalse(bears(un))

    def test_touch_is_not_a_leg(self):
        rows = list(BASE); rows[5] = (100, 101, 98, 99); rows[6] = (99, 110, 98.5, 109)
        bl, un = gb(case(rows), tick=0.25)
        self.assertFalse(bulls(bl)); self.assertFalse([r for r in bulls(un) if r["candle"] == 3])

    def test_touch_is_not_a_leg_bear(self):
        rows = list(BASE); rows[5] = (100, 101, 98, 99); rows[6] = (99, 110, 98.5, 109)
        bl, un = gb(C(ts(10), mirror(rows)), tick=0.25)
        self.assertFalse(bears(bl))

    def test_tick_grid_float_noise_is_a_touch(self):
        rows = list(BASE); rows[5] = (100, 101, 98 - 1e-9, 99); rows[6] = (99, 110, 98.5, 109)
        self.assertFalse(bulls(gb(case(rows), tick=0.25)[0]))
        self.assertTrue(bulls(gb(case(rows), tick=None)[0]))   # without tick the noise counts

    def test_no_prior_swing_low_no_candidate(self):
        rows = [(101, 102, 98, 100), R2, BRK, R4, LEG, G2, G3]   # first candle can't be a swing
        bl, un = gb(C(ts(10), rows), tick=0.25)
        self.assertFalse([r for r in bulls(bl) + bulls(un) if r["candle"] == 2])

    # Gap must go through the breaker candle (trader's choice): the gap's zone contains the breaker high
    # (bear: low), edge included. Closing beyond the breaker candle is no longer required or sufficient.
    def _both(self, rows, want):
        for bear in (False, True):
            with self.subTest(bear=bear):
                bl, un = gb(C(ts(10), mirror(rows) if bear else rows), tick=0.25)
                sel = bears if bear else bulls
                got = [r for r in sel(bl) if r["candle"] == 3]
                self.assertEqual(len(got), want)
                if want:
                    lvl = got[0]["bottom"] if bear else got[0]["top"]
                    self.assertEqual(got[0]["confirm"], 7)
                    self.assertTrue(got[0]["gap"]["bottom"] <= lvl <= got[0]["gap"]["top"])
                else:
                    self.assertEqual([r["candle"] for r in sel(un)], [3])

    def test_gap_containing_the_breaker_high_confirms(self):
        self._both(BASE, 1)                                          # gap 106-108.5 contains 108

    def test_gap_entirely_below_the_high_does_not_confirm(self):
        rows = list(BASE); rows[7] = (109, 112, 107, 111)           # gap 106-107; candles 6 and 7 close above 108
        self._both(rows, 0)

    def test_gap_entirely_above_the_high_does_not_confirm(self):
        rows = list(BASE); rows[5] = (100, 108.25, 97, 98)          # gap 108.25-108.5 sits above 108
        self._both(rows, 0)

    def test_gap_bottom_exactly_at_the_high_counts(self):
        rows = list(BASE); rows[5] = (100, 108, 97, 98)             # gap 108-108.5
        self._both(rows, 1)

    def test_gap_top_exactly_at_the_high_counts(self):
        rows = list(BASE); rows[7] = (109, 112, 108, 111)           # gap 106-108
        self._both(rows, 1)

    def test_vi_extended_zone_containing_the_high_counts(self):
        # wick gap 106-107 is below 108; the 2-3 volume imbalance (body 107.5 -> 108.5) extends the top to 108.5
        rows = list(BASE); rows[6] = (98, 110, 97, 107.5); rows[7] = (108.5, 112, 107, 111)
        self._both(rows, 1)
        g = bulls(gb(case(rows), tick=0.25)[0])[0]["gap"]
        self.assertEqual((g["core_top"], g["top"]), (107, 108.5))

    def test_close_without_gap_does_not_confirm(self):
        rows = list(BASE); rows[7] = (109, 112, 100.5, 111)   # low 100.5 not above candle 5 high 101
        bl, un = gb(case(rows), tick=0.25)
        self.assertFalse(bulls(bl))
        u = bulls(un)[0]
        self.assertEqual((u["candle"], u["leg"], u["confirm"], u["gap"]), (3, 5, None, None))

    def test_colour_agnostic(self):
        for brk in [(107, 108, 102, 103), (105, 108, 102, 105), (103, 108, 102, 107)]:   # down, doji, up
            rows = list(BASE); rows[3] = brk
            self.assertEqual(bulls(gb(case(rows), tick=0.25)[0])[0]["candle"], 3, brk)

    def _window_rows(self, fill):
        # Pad high 107 stays under the breaker high 108, so the leg candle does not become a second swing high.
        # c3 = 7 + fill. Step-1 index is 1. Inclusive count = c3 - 1 + 1 = 7 + fill.
        pad = (100, 107, 99.5, 100)
        rows = list(BASE)
        return rows[:6] + [pad] * fill + rows[6:]

    def test_sixty_from_step1_count_of_60_passes_61_fails(self):
        # Both ends counted: count 60 is allowed, count 61 is not.
        # fill 53 -> c3 = 60, count = 60. fill 54 -> c3 = 61, count = 61.
        for bear in (False, True):
            with self.subTest(bear=bear):
                def run(fill):
                    rows = self._window_rows(fill)
                    return gb(C(ts(10), mirror(rows) if bear else rows), tick=0.25)
                sel = bears if bear else bulls
                bl, un = run(53)
                got = sel(bl)
                self.assertEqual(len(got), 1)
                self.assertEqual((got[0]["confirm"], got[0]["candle_count"], got[0]["prior_swing"]["index"]), (60, 60, 1))
                self.assertEqual(got[0]["candle_count"], got[0]["confirm"] - got[0]["step1_swing"]["index"] + 1)
                bl, un = run(54)
                self.assertFalse(sel(bl))
                self.assertEqual([r["candle"] for r in sel(un)], [3])
                self.assertIsNone(sel(un)[0]["candle_count"])
                self.assertIsNone(sel(un)[0]["confirm"])

    def test_custom_cap(self):
        # confirm index 7, step-1 index 1, inclusive count 7. Allowed when max_confirm >= 7.
        self.assertFalse(bulls(gb(case(), tick=0.25, max_confirm=6)[0]))
        got = bulls(gb(case(), tick=0.25, max_confirm=7)[0])
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["candle_count"], 7)
        rows = mirror(BASE)
        self.assertFalse(bears(gb(C(ts(10), rows), tick=0.25, max_confirm=6)[0]))
        got = bears(gb(C(ts(10), rows), tick=0.25, max_confirm=7)[0])
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["candle_count"], 7)

    def test_gap_candle_1_before_leg_does_not_count(self):
        # leg moves to candle 6 (candle 5 only reaches 98.5); the gap 5-6-7 starts before the leg
        rows = list(BASE); rows[5] = (100, 101, 98.5, 99)
        bl, un = gb(case(rows), tick=0.25)
        self.assertFalse(bulls(bl))
        u = bulls(un)[0]
        self.assertEqual((u["candle"], u["leg"]), (3, 6))

    def test_gap_candle_1_may_be_leg_candle(self):
        b = bulls(gb(case(), tick=0.25)[0])[0]
        self.assertEqual(b["gap"]["index"] - 1, b["leg"])   # c1 = 5 = leg

    def test_earliest_gap_wins(self):
        rows = BASE + [(111, 113, 110, 112), (112, 120, 112, 119), (119, 125, 114, 124)]   # second gap 9-10-11
        b = bulls(gb(case(rows), tick=0.25)[0])[0]
        self.assertEqual(b["confirm"], 7)

    def test_later_gap_confirms_if_first_fails(self):
        # gap 106-107, below 108. Candle 6 tops at exactly 108, so the breaker high is not exceeded before the later gap
        rows = list(BASE); rows[6] = (98, 108, 97, 106); rows[7] = (106, 107.5, 107, 107)
        rows += [(107, 107.75, 106, 107.5), (107.5, 115, 107, 114), (114, 118, 109, 117)]    # gap 8-9-10: 107.75-109
        b = bulls(gb(case(rows), tick=0.25)[0])[0]
        self.assertEqual((b["confirm"], b["gap"]["index"]), (10, 9))

    def test_time_gap_rule(self):
        cs = case()
        cs = cs[:7] + [(cs[7][0] + 3600,) + cs[7][1:]]   # missing hour inside RTH before c3: not an FVG
        bl, un = gb(cs, tick=0.25, step=900)
        self.assertFalse(bulls(bl)); self.assertEqual(bulls(un)[0]["candle"], 3)

    def test_later_intact_swing_low_is_its_own_start(self):
        # Swing lows at 1 (96) and 3 (98), then a swing high at 5. Nothing before that swing high trades
        # below 96, and the leg at 7 trades below 98 but not below 96. The later swing low is its own start.
        # The earlier swing low never gets a leg, so it produces no breaker.
        rows = [(100, 101, 99, 100), (99, 100, 96, 99), (99, 101, 99, 100), (100, 101, 98, 100), R2, BRK, R4,
                LEG, G2, G3]
        found = bulls(gb(C(ts(10), rows), tick=0.25)[0])
        b = [x for x in found if x["candle"] == 5][0]
        self.assertEqual((b["prior_swing"]["index"], b["leg"], b["confirm"], b["candle_count"]), (3, 7, 9, 7))
        self.assertFalse([x for x in found if x["prior_swing"]["index"] == 1])

    def test_step1_swing_is_before_the_breaker_candle(self):
        # The step-1 swing is identified first, so its candle is before the breaker candle.
        b = bulls(gb(case(), tick=0.25)[0])[0]
        self.assertLess(b["prior_swing"]["index"], b["candle"])
        self.assertEqual(b["step1_swing"]["index"], b["prior_swing"]["index"])

    # ---- Raid first and extreme intact (the trader's choices, choices G and H in generalized_breaker.py) ----
    def _cand(self, rows, bear, tick=0.25):
        """Returns (kept, listed_unconfirmed) for the candidate at candle 3 of the bullish case (bear: mirrored)."""
        bl, un = gb(C(ts(10), mirror(rows) if bear else rows), tick=tick)
        sel = bears if bear else bulls
        return ([r for r in sel(bl) if r["candle"] == 3], [r for r in sel(un) if r["candle"] == 3])

    def _check(self, rows, kept, listed):
        for bear in (False, True):
            with self.subTest(bear=bear):
                got, un = self._cand(rows, bear)
                self.assertEqual((len(got), len(un)), (kept, listed))

    def test_both_rules_pass(self):
        # BASE: candles 2 and 3 stay above the prior swing low 98; the only candle between the breaker candle and
        # candle 1 of the gap (candle 4) stays below the breaker high 108. Gap candle 2 (high 110) is not tested.
        self._check(BASE, 1, 0)
        self.assertGreater(BASE[6][1], BASE[3][1])

    def test_step2_swing_candle_is_the_raid(self):
        # The step-2 candle may raid the step-1 swing. That candle is the leg, and the pair still confirms.
        rows = list(BASE); rows[3] = (103, 108, 97, 104)            # breaker low 97 < step-1 low 98
        for bear in (False, True):
            with self.subTest(bear=bear):
                got, un = self._cand(rows, bear)
                self.assertEqual((len(got), len(un)), (1, 0))
                b = got[0]
                self.assertEqual((b["candle"], b["leg"], b["prior_swing"]["index"], b["confirm"]), (3, 3, 1, 7))
                self.assertEqual(b["candle_count"], 7)
                self.assertIs(b["step1_swing"], b["prior_swing"])

    def test_rule1_equal_to_the_step1_swing_is_not_a_raid(self):
        rows = list(BASE); rows[3] = (103, 108, 98, 104)            # breaker candle low exactly 98
        self._check(rows, 1, 0)
        got, _ = self._cand(rows, False)
        self.assertEqual(got[0]["leg"], 5)                          # equal is not the raid; the later candle is

    def test_step2_one_tick_past_the_start_is_the_raid(self):
        rows = list(BASE); rows[3] = (103, 108, 97.75, 104)
        for bear in (False, True):
            with self.subTest(bear=bear):
                got, un = self._cand(rows, bear)
                self.assertEqual((len(got), len(un)), (1, 0))
                self.assertEqual(got[0]["leg"], got[0]["candle"])

    def test_rule1_tick_grid_noise_is_equal(self):
        rows = list(BASE); rows[3] = (103, 108, 98 - 1e-9, 104)
        got, _ = self._cand(rows, False)
        self.assertEqual((len(got), got[0]["leg"]), (1, 5))         # tick grid: still equal, so the later candle is the leg
        got, _ = self._cand(rows, False, tick=None)
        self.assertEqual((len(got), got[0]["leg"]), (1, 3))         # without tick the noise is the raid, on the step-2 candle

    def test_nq_example_step2_candle_is_the_raid(self):
        # Bearish: step-1 swing high 6791.25 at candle 1. Breaker candle 3 is the swing low.
        # A high strictly above 6791.25 means that candle is the raid. A high equal to it is not.
        def rows(brk_high):
            return [(6785, 6788, 6783, 6786), (6787, 6791.25, 6785, 6789), (6789, 6790, 6787.5, 6788),
                    (6788, brk_high, 6786.5, 6790), (6790, 6795, 6789, 6794), (6794, 6794.5, 6785, 6786),
                    (6786, 6786.25, 6783, 6784)]
        def bear3(rs):
            bl, un = gb(C(ts(10), rs), tick=0.25)
            return [r for r in bears(bl) if r["candle"] == 3], [r for r in bears(un) if r["candle"] == 3]
        got, un = bear3(rows(6794.25))
        self.assertEqual(un, [])
        self.assertEqual(len(got), 1)
        b = got[0]
        self.assertEqual((b["prior_swing"]["index"], b["leg"], b["confirm"], b["candle_count"]), (1, 3, 6, 6))
        self.assertEqual((b["bottom"], b["top"]), (6786.5, 6794.25))
        got, un = bear3(rows(6791.5))                                # one tick above the step-1 swing high
        self.assertEqual((len(got), un, got[0]["leg"]), (1, [], 3))
        got, un = bear3(rows(6791.25))                               # exactly equal: the later candle is the leg
        self.assertEqual((len(got), un), (1, []))
        b = got[0]
        self.assertEqual((b["prior_swing"]["index"], b["leg"], b["confirm"], b["candle_count"]), (1, 4, 6, 6))
        self.assertEqual((b["bottom"], b["top"]), (6786.5, 6791.25))

    def _rule2_rows(self, x_high):
        # candle 5 sits between the confirmed breaker candle (3) and candle 1 of the gap (6, the leg)
        rows = list(BASE)
        rows.insert(5, (104, x_high, 103, 104))
        return rows

    def test_rule2_candle_before_the_gap_trades_past_the_extreme(self):
        rows = self._rule2_rows(108.25)                               # above the breaker high 108
        self._check(rows, 0, 1)                                       # no breaker; stays listed as unconfirmed
        got, un = self._cand(rows, False)
        self.assertEqual((un[0]["leg"], un[0]["confirm"]), (6, None))

    def test_rule2_equal_to_the_extreme_is_allowed(self):
        rows = self._rule2_rows(108)
        self._check(rows, 1, 0)
        b = self._cand(rows, False)[0][0]
        self.assertEqual((b["leg"], b["gap"]["index"] - 1, b["confirm"]), (6, 6, 8))

    def test_rule2_tick_grid_noise_is_equal(self):
        rows = self._rule2_rows(108 + 1e-9)
        self.assertEqual(len(self._cand(rows, False)[0]), 1)
        self.assertEqual(len(self._cand(rows, False, tick=None)[0]), 0)

    def test_rule2_later_gap_cannot_rescue_a_broken_extreme(self):
        rows = self._rule2_rows(108.25) + [(111, 113, 110, 112), (112, 120, 112, 119), (119, 125, 114, 124)]
        # a second gap (9-10-11) also contains 108 but starts after the extreme was broken, so it fails too
        got, un = self._cand(rows, False)
        self.assertEqual((len(got), len(un)), (0, 1))

    def test_rule2_break_before_the_leg_blocks_a_gap_that_starts_at_the_leg(self):
        # X (candle 5) breaks the extreme before the leg (candle 6) and the gap starts at the leg
        rows = self._rule2_rows(110)
        got, un = self._cand(rows, False)
        self.assertEqual((len(got), un[0]["leg"]), (0, 6))

    def test_breach_strictly_between_step1_and_step2_rejects_the_pair(self):
        # A candle strictly between the step-1 swing and the step-2 swing raids the step-1 swing.
        # That pair is not a breaker, and it is not listed as unconfirmed.
        rows = list(BASE)
        rows[2] = (100, 104, 97, 103)                                # low 97 < step-1 low 98
        for bear in (False, True):
            with self.subTest(bear=bear):
                got, un = self._cand(rows, bear)
                self.assertEqual((got, un), ([], []))

    def test_one_step1_starts_several_breakers(self):
        # One swing low at index 1. Swing highs at 3 and 5, neither preceded by a raid of that low.
        # Candle 6 raids it and is candle 1 of one gap whose zone contains both highs.
        for bear in (False, True):
            with self.subTest(bear=bear):
                rows = mirror(SEVERAL) if bear else SEVERAL
                bl, _ = gb(C(ts(10), rows), tick=0.25)
                sel = bears if bear else bulls
                got = sel(bl)
                self.assertEqual(sorted(r["candle"] for r in got), [3, 5])
                for r in got:
                    self.assertEqual(r["prior_swing"]["index"], 1)
                    self.assertIs(r["step1_swing"], r["prior_swing"])
                    self.assertEqual((r["leg"], r["confirm"], r["candle_count"]), (6, 8, 8))

    def test_two_intact_step1_swings_each_pair_with_the_same_breaker(self):
        # Two swing lows are still intact at one swing high, and one later candle raids both.
        # Each pair is its own record. The candle count is measured from that pair's step-1 candle.
        for bear in (False, True):
            with self.subTest(bear=bear):
                rows = mirror(TWO_STARTS) if bear else TWO_STARTS
                bl, _ = gb(C(ts(10), rows), tick=0.25)
                sel = bears if bear else bulls
                got = [r for r in sel(bl) if r["candle"] == 5]
                self.assertEqual(sorted(r["prior_swing"]["index"] for r in got), [1, 3])
                by = {r["prior_swing"]["index"]: r for r in got}
                self.assertEqual(by[1]["leg"], by[3]["leg"])
                self.assertEqual(by[1]["confirm"], by[3]["confirm"])
                self.assertEqual((by[1]["confirm"], by[1]["candle_count"]), (8, 8))
                self.assertEqual(by[3]["candle_count"], 6)             # 8 - 3 + 1

    def test_record_reports_step1_swing_and_candle_count(self):
        for bear in (False, True):
            with self.subTest(bear=bear):
                rows = mirror(BASE) if bear else list(BASE)
                bl, _ = gb(C(ts(10), rows), tick=0.25)
                sel = bears if bear else bulls
                b = sel(bl)[0]
                self.assertEqual(b["prior_swing"]["index"], 1)
                self.assertIs(b["step1_swing"], b["prior_swing"])
                self.assertEqual(b["candle_count"], b["confirm"] - b["step1_swing"]["index"] + 1)
                self.assertEqual(b["candle_count"], 7)


SEVERAL = [
    (101, 105, 102, 104),   # 0
    (104, 104, 100, 103),   # 1 step-1 swing low 100
    (103, 109, 103, 108),   # 2
    (108, 120, 104, 110),   # 3 swing high 120
    (110, 110, 106, 108),   # 4
    (108, 115, 107, 112),   # 5 swing high 115
    (112, 114, 99, 113),    # 6 raid of 100, and candle 1 of the gap (high 114)
    (113, 118, 112, 117),   # 7
    (117, 130, 121, 128),   # 8 candle 3; zone 114-121 contains 115 and 120
]

TWO_STARTS = [
    (110, 112, 100, 108),   # 0
    (108, 109, 90, 100),    # 1 step-1 swing low 90
    (100, 108, 96, 106),    # 2
    (106, 107, 95, 100),    # 3 step-1 swing low 95
    (100, 112, 98, 110),    # 4
    (110, 120, 104, 112),   # 5 swing high 120
    (112, 113, 89, 100),    # 6 raids both lows; candle 1 of the gap (high 113)
    (100, 116, 99, 115),    # 7
    (115, 130, 121, 128),   # 8 candle 3; zone 113-121 contains 120
]


if __name__ == "__main__":
    unittest.main()
