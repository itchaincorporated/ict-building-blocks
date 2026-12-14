"""Tests for trendline_liquidity.py."""
import os, sys, unittest
from ict_blocks.trendline_liquidity import (
    trendline_liquidity, unraided_trendline_liquidity, line_price_at, atr_at,
)


def bars(lows, highs=None):
    """Build (t, o, h, l, c) candles from a lows list. Highs default to low+10."""
    out = []
    for i, lo in enumerate(lows):
        hi = (highs[i] if highs is not None else lo + 10)
        mid = (hi + lo) / 2
        out.append((i, mid, hi, lo, mid))
    return out


def rising_line(mid_offset=0.0, after_low=None, between_extra=None, span=16, pad=16):
    """Candles with exactly three rising swing lows spanning `span` bars (default 16 >= 15).

    S1 at `pad`, S2 at pad+span//2, S3 at pad+span, priced 100, 102+mid_offset, 104.
    All other lows sit on a flat plateau so no extra swing lows form.
    Optional `between_extra` sets a low between S2 and S3 (to void structure).
    Optional `after_low` sets the low of the bar two after Sn for the taken check.
    """
    s1 = pad
    s2 = pad + span // 2
    s3 = pad + span
    n = s3 + 6
    base = 110.0
    lows = [base] * n
    lows[s1 - 1], lows[s1], lows[s1 + 1] = 105.0, 100.0, 105.0
    lows[s2 - 1], lows[s2], lows[s2 + 1] = 105.0, 102.0 + mid_offset, 105.0
    lows[s3 - 1], lows[s3], lows[s3 + 1] = 105.0, 104.0, 105.0
    if between_extra is not None:
        lows[(s2 + s3) // 2] = between_extra
    if after_low is not None:
        lows[s3 + 2] = after_low
    highs = [lo + 8 for lo in lows]
    return bars(lows, highs), s1, s2, s3


class TrendlineLiquidity(unittest.TestCase):
    def test_min_touches_default_finds_three(self):
        cs, s1, s2, s3 = rising_line()
        r = trendline_liquidity(cs)
        bears = [x for x in r if x["kind"] == "bear" and x["s1_index"] == s1 and x["sn_index"] == s3]
        self.assertEqual(len(bears), 1)
        self.assertEqual(bears[0]["n_touches"], 3)
        self.assertEqual([t["price"] for t in bears[0]["touches"]], [100.0, 102.0, 104.0])
        self.assertEqual([t["index"] for t in bears[0]["touches"]], [s1, s2, s3])
        self.assertEqual(bears[0]["length"], s3 - s1)

    def test_min_touches_rejects_two(self):
        # Only two rising swing lows spanning >=15: no 3-touch line
        lows = [110.0] * 40
        lows[5], lows[4], lows[6] = 100.0, 105.0, 105.0
        lows[25], lows[24], lows[26] = 102.0, 105.0, 105.0
        r = trendline_liquidity(bars(lows), min_touches=3)
        self.assertEqual([x for x in r if x["kind"] == "bear"], [])

    def test_min_touches_param_allows_two(self):
        lows = [110.0] * 40
        lows[5], lows[4], lows[6] = 100.0, 105.0, 105.0
        lows[25], lows[24], lows[26] = 102.0, 105.0, 105.0
        r = trendline_liquidity(bars(lows), min_touches=2)
        bears = [x for x in r if x["kind"] == "bear"]
        self.assertTrue(any(x["n_touches"] == 2 and x["length"] >= 15 for x in bears))

    def test_min_length_rejects_short_line(self):
        cs, s1, s2, s3 = rising_line(span=8)
        r = trendline_liquidity(cs)  # default min_length=15
        bears = [x for x in r if x["kind"] == "bear" and x["s1_index"] == s1 and x["sn_index"] == s3]
        self.assertEqual(bears, [])

    def test_min_length_param_allows_short(self):
        cs, s1, s2, s3 = rising_line(span=8)
        r = trendline_liquidity(cs, min_length=8)
        bears = [x for x in r if x["kind"] == "bear" and x["s1_index"] == s1 and x["sn_index"] == s3]
        self.assertEqual(len(bears), 1)
        self.assertEqual(bears[0]["length"], 8)

    def test_atr_band_inside(self):
        cs, s1, s2, s3 = rising_line(mid_offset=0.3)
        r = trendline_liquidity(cs, atr_mult=0.5)
        bears = [x for x in r if x["kind"] == "bear" and x["s1_index"] == s1 and x["sn_index"] == s3]
        self.assertEqual(len(bears), 1)
        self.assertGreater(bears[0]["tolerance"], 0.0)
        self.assertAlmostEqual(bears[0]["tolerance"], 0.5 * bears[0]["atr"])

    def test_atr_band_outside(self):
        # Tiny ranges -> small ATR; mid_offset 1.0 exceeds 0.5*ATR
        cs, s1, s2, s3 = rising_line(mid_offset=1.0)
        tight = [(t, l + 0.1, l + 0.2, l, l + 0.1) for (t, o, h, l, c) in cs]
        r = trendline_liquidity(tight, atr_mult=0.5)
        bears = [x for x in r if x["kind"] == "bear" and x["s1_index"] == s1 and x["sn_index"] == s3]
        self.assertEqual(bears, [])

    def test_atr_mult_wider_accepts(self):
        cs, s1, s2, s3 = rising_line(mid_offset=1.0)
        tight = [(t, l + 0.1, l + 0.2, l, l + 0.1) for (t, o, h, l, c) in cs]
        r = trendline_liquidity(tight, atr_mult=10.0)
        bears = [x for x in r if x["kind"] == "bear" and x["s1_index"] == s1 and x["sn_index"] == s3]
        self.assertEqual(len(bears), 1)

    def test_atr_at_helper(self):
        highs = [10, 12, 11, 13, 12]
        lows = [8, 9, 9, 10, 9]
        closes = [9, 11, 10, 12, 11]
        # TR i=2,3,4 = 2,3,3; avg = 8/3
        self.assertAlmostEqual(atr_at(highs, lows, closes, 4, period=3), 8.0 / 3.0)

    def test_close_through_line_allowed(self):
        cs, s1, s2, s3 = rising_line()
        i = (s2 + s3) // 2
        t, o, h, l, c = cs[i]
        # close below the diagonal, low stays above S2=102
        cs[i] = (t, 104.0, 104.5, 102.3, 102.4)
        r = trendline_liquidity(cs)
        bears = [x for x in r if x["kind"] == "bear" and x["s1_index"] == s1 and x["sn_index"] == s3]
        self.assertEqual(len(bears), 1)

    def test_lower_low_voids(self):
        cs, s1, s2, s3 = rising_line(between_extra=101.5)  # 101.5 < S2=102
        r = trendline_liquidity(cs)
        bears = [x for x in r if x["kind"] == "bear" and x["s1_index"] == s1 and x["sn_index"] == s3]
        self.assertEqual(bears, [])

    def test_wick_below_s1_marks_taken(self):
        cs, s1, s2, s3 = rising_line(after_low=99.5)
        take_i = s3 + 2
        t, o, h, l, c = cs[take_i]
        cs[take_i] = (t, 105.0, 106.0, 99.5, 104.0)
        r = trendline_liquidity(cs)
        bears = [x for x in r if x["kind"] == "bear" and x["s1_index"] == s1 and x["sn_index"] == s3]
        self.assertEqual(len(bears), 1)
        self.assertEqual(bears[0]["taken_index"], take_i)

    def test_not_taken_when_held(self):
        cs, s1, s2, s3 = rising_line(after_low=105)
        r = trendline_liquidity(cs)
        bears = [x for x in r if x["kind"] == "bear" and x["s1_index"] == s1 and x["sn_index"] == s3]
        self.assertEqual(len(bears), 1)
        self.assertIsNone(bears[0]["taken_index"])

    def test_bullish_mirror(self):
        pad, span = 16, 16
        s1, s2, s3 = pad, pad + span // 2, pad + span
        n = s3 + 6
        base = 100.0
        highs = [base] * n
        highs[s1 - 1], highs[s1], highs[s1 + 1] = 105.0, 110.0, 105.0
        highs[s2 - 1], highs[s2], highs[s2 + 1] = 105.0, 108.0, 105.0
        highs[s3 - 1], highs[s3], highs[s3 + 1] = 105.0, 106.0, 105.0
        lows = [h - 8 for h in highs]
        cs = bars(lows, highs)
        take_i = s3 + 2
        t, o, h, l, c = cs[take_i]
        cs[take_i] = (t, 104.0, 110.5, 103.0, 105.0)
        r = trendline_liquidity(cs)
        bulls = [x for x in r if x["kind"] == "bull" and x["s1_index"] == s1 and x["sn_index"] == s3]
        self.assertEqual(len(bulls), 1)
        self.assertEqual([t["price"] for t in bulls[0]["touches"]], [110.0, 108.0, 106.0])
        self.assertEqual(bulls[0]["taken_index"], take_i)

    def test_line_price_helper(self):
        line = {"x1": 2, "y1": 100.0, "xn": 18, "yn": 104.0}
        self.assertAlmostEqual(line_price_at(line, 10), 102.0)

    def test_ohlc_tuple_forms_accepted(self):
        cs, s1, s2, s3 = rising_line()
        a = [(t, h, l) for (t, o, h, l, c) in cs]
        b = [(t, h, l, c) for (t, o, h, l, c) in cs]
        ra = [x for x in trendline_liquidity(a) if x["kind"] == "bear" and x["s1_index"] == s1]
        rb = [x for x in trendline_liquidity(b) if x["kind"] == "bear" and x["s1_index"] == s1]
        rc = [x for x in trendline_liquidity(cs) if x["kind"] == "bear" and x["s1_index"] == s1]
        self.assertEqual(len(ra), len(rb))
        self.assertEqual(len(rb), len(rc))
        self.assertTrue(ra)

    def test_unraided_before_take(self):
        cs, s1, s2, s3 = rising_line(after_low=99.5)
        take_i = s3 + 2
        t, o, h, l, c = cs[take_i]
        cs[take_i] = (t, 105.0, 106.0, 99.5, 104.0)
        before = unraided_trendline_liquidity(cs, take_i - 1)
        bears = [x for x in before if x["kind"] == "bear" and x["s1_index"] == s1 and x["sn_index"] == s3]
        self.assertEqual(len(bears), 1)
        self.assertIsNone(bears[0]["taken_index"])
        after = unraided_trendline_liquidity(cs, take_i)
        bears_after = [x for x in after if x["kind"] == "bear" and x["s1_index"] == s1 and x["sn_index"] == s3]
        self.assertEqual(bears_after, [])

    def test_unraided_requires_sn_confirmed(self):
        cs, s1, s2, s3 = rising_line()
        early = unraided_trendline_liquidity(cs, s3 - 1)
        bears = [x for x in early if x["kind"] == "bear" and x["s1_index"] == s1 and x["sn_index"] == s3]
        self.assertEqual(bears, [])
        later = unraided_trendline_liquidity(cs, s3 + 1)
        bears = [x for x in later if x["kind"] == "bear" and x["s1_index"] == s1 and x["sn_index"] == s3]
        self.assertEqual(len(bears), 1)


if __name__ == "__main__":
    unittest.main()
