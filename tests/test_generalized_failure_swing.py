import os, sys, unittest
from ict_blocks.generalized_failure_swing import failure_swings as fs, patterns, DEFAULT_MAX_CONFIRM
from tests.test_order_block_2016 import C, ts, STEP

# Bearish failure swing (M): 1 = A (high 110); 3 = L (low 100); 5 = B (high 107 <= 110), confirmed by 6;
# bearish gap c1=6 (low 101), c3=8 (high 98): zone 98-101 contains L = 100.
BASE = [(100, 101, 99, 100), (100, 110, 99, 108), (108, 109, 104, 105), (105, 106, 100, 101),
        (101, 104, 101, 103), (103, 107, 102, 104), (104, 105, 101, 102),
        (102, 102.5, 96, 97), (97, 98, 95, 96)]
FILL = (102, 103, 101.5, 102)

# Displacement-gap variants of BASE (rows 6-8 = gap candles 1-3), Trader's choice: the gap's zone
# (VI-extended) must contain L = 100; an edge touch counts.
GAP_VARIANTS = {
    "contains": {},                                                               # gap 98-101
    # Gap 97-99.5 sits entirely below L. Candle 7's high is level with candle 5's low so
    # candles 5-7 are not a second gap that would merge upward across L.
    "below": {6: (104, 105, 99.5, 100), 7: (100, 102, 96, 97), 8: (97, 97, 95, 96)},
    "above": {8: (97, 100.5, 95, 96)},                                            # gap 100.5-101
    "top_at_L": {6: (104, 105, 100, 101), 7: (101, 101.5, 96, 97)},               # gap 98-100
    "bottom_at_L": {8: (97, 100, 95, 96)},                                        # gap 100-101
    "vi": {7: (102, 102.5, 96, 100.75), 8: (99.5, 100.5, 95, 96)},                # wick gap 100.5-101, VI to 99.5
}


def with_gap(name):
    rows = list(BASE)
    for i, r in GAP_VARIANTS[name].items():
        rows[i] = r
    return rows


def mirror(rows):
    return [(300 - o, 300 - l, 300 - h, 300 - c) for o, h, l, c in rows]


def case(rows=None, fill=0):
    rows = list(rows or BASE)
    if fill:
        rows = rows[:7] + [FILL] * fill + rows[7:]
    return C(ts(10), rows)


def of(res, kind):
    return [r for r in res if r["kind"] == kind]


class GeneralizedFailureSwing(unittest.TestCase):
    def test_default_cap_is_60(self):
        self.assertEqual(DEFAULT_MAX_CONFIRM, 60)   # the trader's choice

    def test_basic_bearish(self):
        bl, un = fs(case(), tick=0.25)
        bl = of(bl, "bear")
        self.assertEqual(len(bl), 1)
        r = bl[0]
        self.assertEqual((r["a"], r["l"], r["b"], r["confirm"]), (1, 3, 5, 8))
        self.assertEqual((r["a_price"], r["l_price"], r["b_price"]), (110, 100, 107))
        self.assertEqual((r["bottom"], r["top"]), (100, 107))
        self.assertEqual(r["gap"]["index"], 7)
        self.assertFalse(of(un, "bear"))

    def test_basic_bullish_mirror(self):
        bl, un = fs(C(ts(10), mirror(BASE)), tick=0.25)
        bl = of(bl, "bull")
        self.assertEqual(len(bl), 1)
        r = bl[0]
        self.assertEqual((r["a"], r["l"], r["b"], r["confirm"]), (1, 3, 5, 8))
        self.assertEqual((r["bottom"], r["top"]), (193, 200))   # B's low up to L
        self.assertFalse(of(un, "bull"))

    def test_equal_highs_allowed(self):
        rows = list(BASE); rows[5] = (103, 110, 102, 104)
        self.assertEqual(len(of(fs(case(rows), tick=0.25)[0], "bear")), 1)

    def test_equal_lows_allowed_bull(self):
        rows = list(BASE); rows[5] = (103, 110, 102, 104)
        self.assertEqual(len(of(fs(C(ts(10), mirror(rows)), tick=0.25)[0], "bull")), 1)

    def test_higher_high_is_not_a_failure(self):
        rows = list(BASE); rows[5] = (103, 111, 102, 104)
        bl, un = fs(case(rows), tick=0.25)
        self.assertFalse([r for r in of(bl + un, "bear") if r["a"] == 1])

    def test_lower_low_is_not_a_failure_bull(self):
        rows = list(BASE); rows[5] = (103, 111, 102, 104)
        bl, un = fs(C(ts(10), mirror(rows)), tick=0.25)
        self.assertFalse([r for r in of(bl + un, "bull") if r["a"] == 1])

    def test_tick_grid_float_noise_is_equal(self):
        rows = list(BASE); rows[5] = (103, 110 + 1e-9, 102, 104)
        self.assertEqual(len(of(fs(case(rows), tick=0.25)[0], "bear")), 1)
        self.assertFalse([r for r in of(fs(case(rows))[0], "bear") if r["a"] == 1])   # no tick: higher high

    def test_plain_close_below_without_gap_does_not_confirm(self):
        rows = list(BASE); rows[8] = (97, 101, 95, 96)      # c3 high 101 = c1 low: no gap
        bl, un = fs(case(rows), tick=0.25)
        self.assertFalse(of(bl, "bear"))
        self.assertEqual([(r["a"], r["confirm"]) for r in of(un, "bear")], [(1, None)])

    def _gap_case(self, name, ok, zone):
        rows = with_gap(name)
        for cs, kind, z in ((case(rows), "bear", zone), (C(ts(10), mirror(rows)), "bull", (300 - zone[1], 300 - zone[0]) if zone else None)):
            bl, un = fs(cs, tick=0.25)
            if ok:
                self.assertEqual([(r["confirm"], r["gap"]["bottom"], r["gap"]["top"]) for r in of(bl, kind)], [(8, *z)])
            else:
                self.assertFalse(of(bl, kind)); self.assertEqual(len(of(un, kind)), 1)

    def test_gap_containing_L_confirms(self):
        self._gap_case("contains", True, (98, 101))

    def test_gap_entirely_below_L_does_not_confirm(self):
        self._gap_case("below", False, None)

    def test_gap_entirely_above_L_does_not_confirm(self):
        self._gap_case("above", False, None)

    def test_gap_top_exactly_at_L_counts(self):
        self._gap_case("top_at_L", True, (98, 100))

    def test_gap_bottom_exactly_at_L_counts(self):
        self._gap_case("bottom_at_L", True, (100, 101))

    def test_vi_extended_zone_containing_L_counts(self):
        # wick gap 100.5-101 sits above L = 100; the 2-3 volume imbalance (bodies 100.75 -> 99.5) extends it to 99.5
        self._gap_case("vi", True, (99.5, 101))

    def test_60_candle_cap_inclusive(self):
        bl, _ = fs(case(fill=52), tick=0.25)              # c3 = 8 + 52 = 60 = A + 59
        self.assertEqual([r["confirm"] for r in of(bl, "bear") if r["a"] == 1], [60])
        bl, _ = fs(case(fill=53), tick=0.25)              # c3 = 61 = A + 60
        self.assertEqual([r["confirm"] for r in of(bl, "bear") if r["a"] == 1], [61])
        bl, un = fs(case(fill=54), tick=0.25)             # c3 = 62 = A + 61: too late
        self.assertFalse([r for r in of(bl, "bear") if r["a"] == 1])
        self.assertTrue([r for r in of(un, "bear") if r["a"] == 1])

    def test_custom_max_confirm(self):
        bl, un = fs(case(), tick=0.25, max_confirm=6)    # c3 = 8 > 1 + 6
        self.assertFalse(of(bl, "bear")); self.assertEqual(len(of(un, "bear")), 1)

    def test_gap_candle_1_may_be_B(self):
        rows = list(BASE)[:6] + [(104, 105, 96, 97), (97, 98, 95, 96)]   # c1=5 (B), c2=6, c3=7
        bl, _ = fs(case(rows), tick=0.25)
        r = of(bl, "bear")
        self.assertEqual([(x["b"], x["gap"]["index"], x["confirm"]) for x in r], [(5, 6, 7)])

    def test_gap_candle_1_before_B_not_allowed(self):
        rows = list(BASE)[:5] + [(103, 107, 95, 96), (96, 98, 94, 95), (95, 96, 93, 94)]  # c1=4 < B=5
        bl, un = fs(case(rows), tick=0.25)
        self.assertFalse(of(bl, "bear"))
        self.assertEqual([r["b"] for r in of(un, "bear")], [5])

    def test_time_gap_breaks_the_fvg(self):
        cs = case()
        cs = cs[:7] + [(t + 3600, o, h, l, c) for t, o, h, l, c in cs[7:]]
        bl, un = fs(cs, tick=0.25, step=STEP)
        self.assertFalse(of(bl, "bear")); self.assertEqual(len(of(un, "bear")), 1)

    def test_earliest_gap_confirms(self):
        rows = list(BASE) + [(96, 96.5, 94, 94.5), (94.5, 95, 90, 91), (91, 92, 89, 90)]
        bl, _ = fs(case(rows), tick=0.25)
        self.assertEqual([r["confirm"] for r in of(bl, "bear")], [8])

    def test_L_is_the_lowest_swing_low_between(self):
        rows = [(100, 101, 99, 100), (100, 110, 99, 108), (108, 109, 104, 105), (105, 108, 101, 106),
                (106, 107, 103, 104), (104, 106, 100, 101), (101, 105, 102, 104), (104, 107, 103, 105),
                (105, 106, 102, 103), (103, 103.5, 96, 97), (97, 98, 95, 96)]
        r = of(fs(case(rows), tick=0.25)[0], "bear")
        self.assertEqual([(x["a"], x["l"], x["b"], x["l_price"]) for x in r], [(1, 5, 7, 100)])

    def test_L_tie_goes_to_earliest(self):
        rows = [(100, 101, 99, 100), (100, 110, 99, 108), (108, 109, 104, 105), (105, 108, 101, 106),
                (106, 107, 103, 104), (104, 106, 101, 102), (102, 105, 102, 104), (104, 107, 103, 105),
                (105, 106, 102, 103), (103, 103.5, 96, 97), (97, 98, 95, 96)]
        r = of(fs(case(rows), tick=0.25)[0], "bear")
        self.assertEqual([x["l"] for x in r], [3])

    def test_patterns_helper_lists_A_L_B(self):
        p = [x for x in patterns(case(), tick=0.25) if x["kind"] == "bear"]
        self.assertEqual([(x["a"]["index"], x["l"]["index"], x["b"]["index"]) for x in p], [(1, 3, 5)])

    def test_unconfirmed_keeps_zone(self):
        rows = list(BASE)[:7]                               # no gap at all
        bl, un = fs(case(rows), tick=0.25)
        r = of(un, "bear")
        self.assertEqual([(x["bottom"], x["top"], x["gap"], x["chain"]) for x in r], [(100, 107, None, None)])

    def test_one_A_starts_several_failure_swings(self):
        # A at 1 (110). L at 3 (100). B at 5 (107) and B at 8 (108). No candle trades strictly above 110.
        # One displacement after the later B contains L, so each B is its own failure swing.
        rows = [(100, 101, 99, 100), (100, 110, 99, 108), (108, 109, 104, 105), (105, 106, 100, 101),
                (101, 104, 101, 103), (103, 107, 102, 104), (104, 105, 103, 104), (104, 104, 102, 103),
                (103, 108, 103, 107), (107, 108, 101, 102), (102, 102.5, 96, 97), (97, 98, 95, 96)]
        for bear in (True, False):
            with self.subTest(bear=bear):
                cs = case(rows) if bear else C(ts(10), mirror(rows))
                bl, un = fs(cs, tick=0.25)
                kind = "bear" if bear else "bull"
                got = of(bl, kind)
                self.assertEqual([(r["a"], r["l"], r["b"], r["confirm"]) for r in got],
                                 [(1, 3, 5, 11), (1, 3, 8, 11)])
                self.assertFalse(of(un, kind))
                self.assertTrue(all(r["gap"] is not None and r["chain"] is not None for r in got))

    def test_level_with_A_does_not_invalidate(self):
        # Candle 4 trades level with A's high. That equal high is the failure. It does not invalidate A.
        rows = list(BASE)
        rows[4] = (101, 110, 101, 103)
        bl, _ = fs(case(rows), tick=0.25)
        got = [r for r in of(bl, "bear") if r["a"] == 1]
        self.assertEqual([(r["b"], r["b_price"], r["confirm"]) for r in got], [(4, 110, 8)])

    def test_candle_strictly_beyond_A_before_L_drops_that_A(self):
        # Candle 2 trades one tick above A and is a swing high, but no swing low sits between it and A.
        # The old first-B rule still accepted B at 5. The candle check does not: A at 1 cannot start it.
        # The swing high at 2 is the new start.
        rows = list(BASE)
        rows[2] = (108, 110.25, 104, 105)
        for bear in (True, False):
            with self.subTest(bear=bear):
                cs = case(rows) if bear else C(ts(10), mirror(rows))
                bl, un = fs(cs, tick=0.25)
                kind = "bear" if bear else "bull"
                self.assertFalse([r for r in of(bl + un, kind) if r["a"] == 1])
                got = [r for r in of(bl, kind) if r["a"] == 2 and r["b"] == 5]
                self.assertEqual(len(got), 1)
                self.assertEqual(got[0]["confirm"], 8)

    def test_merged_chain_confirms_when_no_single_fvg_contains_L(self):
        # Two bearish FVGs miss L = 100 on their own (104-110 and 90-96). The merged zone contains it.
        # Neither member is extended across L by a volume imbalance.
        rows = [(100, 101, 99, 100), (100, 120, 100, 115), (115, 116, 108, 110), (110, 111, 100, 105),
                (105, 108, 102, 106), (106, 115, 104, 108), (112, 113, 110, 111), (111, 112, 105, 106),
                (104, 104, 103, 103.5), (104, 104, 96, 100), (100, 103, 91, 96), (90, 90, 86, 88)]
        for bear in (True, False):
            with self.subTest(bear=bear):
                cs = case(rows) if bear else C(ts(10), mirror(rows))
                bl, _ = fs(cs, tick=0.25)
                kind = "bear" if bear else "bull"
                got = [r for r in of(bl, kind) if r["a"] == 1 and r["b"] == 5]
                self.assertEqual(len(got), 1, of(bl, kind))
                r = got[0]
                self.assertEqual((r["l"], r["confirm"]), (3, 11))
                self.assertIsNone(r["gap"])
                self.assertGreaterEqual(r["chain"]["n_fvg"], 2)
                lvl = r["l_price"]
                self.assertTrue(r["chain"]["bottom"] <= lvl <= r["chain"]["top"])
                fvgs = [x for x in r["chain"]["items"] if x["type"] == "FVG"]
                self.assertTrue(fvgs)
                self.assertTrue(all(not (x["bottom"] <= lvl <= x["top"]) for x in fvgs))

    def test_chain_last_candle_uses_the_same_60_after_A(self):
        # Confirmation is the chain's last candle. A is index 1, so index 61 is allowed and 62 is not.
        # Same count as a single gap: at most 60 candles after A, not the breaker's both-ends count.
        head = [(100, 101, 99, 100), (100, 120, 100, 115), (115, 116, 108, 110), (110, 111, 100, 105),
                (105, 108, 102, 106), (106, 115, 104, 108)]
        tail = [(112, 113, 110, 111), (111, 112, 105, 106), (104, 104, 103, 103.5), (104, 104, 96, 100),
                (100, 103, 91, 96), (90, 90, 86, 88)]
        pad = (108, 112, 106, 109)  # under A's high, no fair value gap against itself

        def rows(n):
            return head + [pad] * n + tail

        bl, _ = fs(case(rows(50)), tick=0.25)   # chain ends at 11 + 50 = 61 = A + 60
        self.assertEqual([r["confirm"] for r in of(bl, "bear") if r["a"] == 1 and r["b"] == 5], [61])
        bl, un = fs(case(rows(51)), tick=0.25)  # 62 = A + 61
        self.assertFalse([r for r in of(bl, "bear") if r["a"] == 1 and r["b"] == 5])
        self.assertTrue([r for r in of(un, "bear") if r["a"] == 1 and r["b"] == 5 and r["chain"] is None])


if __name__ == "__main__":
    unittest.main(verbosity=2)
