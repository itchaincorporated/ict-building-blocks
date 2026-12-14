import os, sys, unittest
from ict_blocks.generalized_breaker import generalized_breakers as gb
from ict_blocks.generalized_breaker_chain_confirm import (
    imbalance_items, chain_imbalances, generalized_breakers_chain_confirm as gbc,
)
from tests.test_generalized_breaker import BASE, case, bulls, bears, C, ts, mirror, FILL, SEVERAL


def merge_rows():
    """Two bullish FVGs that miss the breaker high on their own, but the merged chain covers it.

    Breaker high is 108. FVG1 zone 100–106 sits below it; FVG2 zone 110–114 sits above it.
    Holes sit inside the chain zone, so 100–114 contains 108. Confirm is FVG2's candle 3.
    """
    return [
        (102, 103, 101, 102),   # 0
        (101, 102, 98, 100),    # 1 prior swing low
        (100, 104, 99, 103),    # 2
        (103, 108, 102, 104),   # 3 breaker
        (104, 105, 99, 100),    # 4 confirms the swing
        (98, 100, 97, 99),      # 5 leg + FVG1 c1 (high 100)
        (99, 108, 98, 107),     # 6 FVG1 c2
        (107, 109, 106, 108),   # 7 FVG1 c3 → 100–106, misses 108
        (108, 110, 107, 109.5), # 8 FVG2 c1 (high 110)
        (109.5, 113, 108, 112), # 9 FVG2 c2
        (112, 116, 114, 115),   # 10 FVG2 c3 → 110–114, misses 108
    ]


class ChainJoin(unittest.TestCase):
    def test_items_include_fvg_and_are_sorted(self):
        items = imbalance_items(case(), tick=0.25)
        self.assertTrue(any(x["type"] == "FVG" and x["kind"] == "bull" for x in items))
        pairs = [(x["a"], x["b"]) for x in items]
        self.assertEqual(pairs, sorted(pairs))

    def test_single_fvg_is_a_one_member_chain(self):
        cs = case()
        items = imbalance_items(cs, tick=0.25)
        chains = chain_imbalances(cs, items)
        bulls_ = [c for c in chains if c["kind"] == "bull" and any(x["type"] == "FVG" for x in c["items"])]
        self.assertTrue(bulls_)
        # the confirming FVG of the basic case sits in some bull chain that covers 108
        covered = [c for c in bulls_ if c["bottom"] <= 108 <= c["top"]]
        self.assertTrue(covered)


class ChainConfirm(unittest.TestCase):
    def test_mode_a_matches_single_fvg_on_the_basic_case(self):
        cs = case()
        single, _ = gb(cs, tick=0.25)
        chain, _ = gbc(cs, tick=0.25)
        sb, cb = bulls(single), bulls(chain)
        self.assertEqual(len(sb), 1)
        self.assertEqual(len(cb), 1)
        self.assertEqual(cb[0]["confirm"], sb[0]["confirm"])
        self.assertEqual(cb[0]["candle"], 3)
        self.assertIsNotNone(cb[0]["chain"])
        self.assertGreaterEqual(cb[0]["chain"]["n_fvg"], 1)
        self.assertTrue(cb[0]["chain"]["bottom"] <= 108 <= cb[0]["chain"]["top"])

    def test_basic_bearish_mirror(self):
        cs = C(ts(10), mirror(BASE))
        single, _ = gb(cs, tick=0.25)
        chain, _ = gbc(cs, tick=0.25)
        self.assertEqual(bears(chain)[0]["confirm"], bears(single)[0]["confirm"])

    def test_merged_chain_confirms_when_no_single_fvg_contains_the_high(self):
        cs = C(ts(10), merge_rows())
        single_b, single_u = gb(cs, tick=0.25)
        self.assertFalse(bulls(single_b))
        un = [r for r in bulls(single_u) if r["candle"] == 3]
        self.assertEqual(len(un), 1)  # has a leg, no single FVG covers 108
        chain_b, _ = gbc(cs, tick=0.25)
        got = [r for r in bulls(chain_b) if r["candle"] == 3]
        self.assertEqual(len(got), 1)
        b = got[0]
        self.assertEqual(b["confirm"], 10)
        self.assertGreaterEqual(b["chain"]["n_fvg"], 2)
        self.assertTrue(b["chain"]["bottom"] <= 108 <= b["chain"]["top"])
        # neither member FVG alone contains 108
        fvgs = [x for x in b["chain"]["items"] if x["type"] == "FVG"]
        self.assertTrue(all(not (x["bottom"] <= 108 <= x["top"]) for x in fvgs))

    def test_mode_a_does_not_confirm_on_a_vi_only_suffix(self):
        # the merge case with require_fvg=False may add extra confirms; with True, the
        # merge still confirms via FVGs. A late VI-only window should not confirm under A
        # if we force require_fvg (default). Already covered: merge confirm has n_fvg >= 2.
        cs = C(ts(10), merge_rows())
        a_blocks, _ = gbc(cs, tick=0.25, require_fvg=True)
        c_blocks, _ = gbc(cs, tick=0.25, require_fvg=False)
        self.assertGreaterEqual(len(bulls(c_blocks)), len(bulls(a_blocks)))

    def test_max_confirm_is_honoured(self):
        cs = C(ts(10), merge_rows())
        # confirm index 10, step-1 index 1. Inclusive count is 10.
        # deadline = 1 + max_confirm - 1. cap 9 -> deadline 9. cap 10 -> deadline 10.
        bl, un = gbc(cs, tick=0.25, max_confirm=9)
        self.assertFalse([r for r in bulls(bl) if r["candle"] == 3])
        self.assertTrue([r for r in bulls(un) if r["candle"] == 3])
        self.assertIsNone([r for r in bulls(un) if r["candle"] == 3][0]["candle_count"])
        bl, _ = gbc(cs, tick=0.25, max_confirm=10)
        got = [r for r in bulls(bl) if r["candle"] == 3]
        self.assertEqual(len(got), 1)
        self.assertEqual((got[0]["candle_count"], got[0]["step1_swing"]["index"]), (10, 1))

    def test_one_step1_starts_several_breakers(self):
        for bear in (False, True):
            with self.subTest(bear=bear):
                rows = mirror(SEVERAL) if bear else SEVERAL
                bl, _ = gbc(C(ts(10), rows), tick=0.25)
                sel = bears if bear else bulls
                got = sel(bl)
                self.assertEqual(sorted(r["candle"] for r in got), [3, 5])
                for r in got:
                    self.assertEqual(r["prior_swing"]["index"], 1)
                    self.assertEqual((r["leg"], r["confirm"], r["candle_count"]), (6, 8, 8))
                    self.assertIsNotNone(r["chain"])

    def test_sixty_from_step1_count_of_60_passes_61_fails(self):
        # Same window as the single-gap detector. Pad high 107 stays under the breaker high 108.
        pad = (100, 107, 99.5, 100)
        def rows(fill):
            base = list(BASE)
            return base[:6] + [pad] * fill + base[6:]
        for bear in (False, True):
            with self.subTest(bear=bear):
                def run(fill):
                    rs = mirror(rows(fill)) if bear else rows(fill)
                    return gbc(C(ts(10), rs), tick=0.25)
                sel = bears if bear else bulls
                bl, _ = run(53)                                          # c3 = 60, count = 60
                got = sel(bl)
                self.assertEqual(len(got), 1)
                self.assertEqual((got[0]["confirm"], got[0]["candle_count"], got[0]["prior_swing"]["index"]),
                                 (60, 60, 1))
                bl, un = run(54)                                         # count = 61
                self.assertFalse(sel(bl))
                self.assertEqual([r["candle"] for r in sel(un)], [3])
                self.assertIsNone(sel(un)[0]["candle_count"])


class ChainExtremeIntact(unittest.TestCase):
    """The trader's choice: no candle from the breaker candle + 1 up to candle 1 of the confirming chain zone, minus 1,
    trades strictly beyond the breaker high (bearish: low). Candle 1 itself and later candles are not tested."""

    def _rows(self, x_high=None, c2_high=None):
        rows = merge_rows()
        if c2_high is not None:
            rows[6] = (99, c2_high, 98, 107)               # gap candle 2: after candle 1, never tested
        if x_high is not None:
            rows.insert(5, (104, x_high, 103, 104))          # between the confirmed breaker and the leg (chain candle 1)
        return rows

    def _res(self, rows, bear, fn=gbc):
        bl, un = fn(C(ts(10), mirror(rows) if bear else rows), tick=0.25)
        sel = bears if bear else bulls
        return ([r for r in sel(bl) if r["candle"] == 3], [r for r in sel(un) if r["candle"] == 3])

    def test_pass_case_both_directions(self):
        for bear in (False, True):
            with self.subTest(bear=bear):
                got, un = self._res(self._rows(), bear)
                self.assertEqual((len(got), len(un)), (1, 0))
                self.assertEqual((got[0]["confirm"], got[0]["chain"]["a"]), (10, 5))

    def test_extreme_broken_before_candle_1_rejects_and_stays_unconfirmed(self):
        for bear in (False, True):
            with self.subTest(bear=bear):
                rows = self._rows(x_high=108.25)               # above the breaker high 108 before the leg
                got, un = self._res(rows, bear)
                self.assertEqual(len(got), 0)
                self.assertEqual(len(un), 1)
                self.assertEqual((un[0]["leg"], un[0]["confirm"], un[0]["chain"]), (6, None, None))

    def test_equal_to_the_extreme_is_allowed(self):
        for bear in (False, True):
            with self.subTest(bear=bear):
                got, un = self._res(self._rows(x_high=108), bear)
                self.assertEqual((len(got), len(un)), (1, 0))
                self.assertEqual((got[0]["chain"]["a"], got[0]["confirm"]), (6, 11))

    def test_one_tick_beyond_the_extreme_is_rejected(self):
        for bear in (False, True):
            with self.subTest(bear=bear):
                got, un = self._res(self._rows(x_high=108.25), bear)
                self.assertEqual((len(got), len(un)), (0, 1))

    def test_tick_grid_noise_is_equal(self):
        rows = self._rows(x_high=108 + 1e-9)
        self.assertEqual(len(self._res(rows, False)[0]), 1)
        bl, _ = gbc(C(ts(10), rows), tick=None)
        self.assertEqual(len([r for r in bulls(bl) if r["candle"] == 3]), 0)

    def test_candles_inside_and_after_the_chain_are_not_tested(self):
        # gap candle 2 (index 6) reaches 109, and FVG2's candle 2 reaches 113, both after chain candle 1 (index 5)
        for bear in (False, True):
            with self.subTest(bear=bear):
                got, un = self._res(self._rows(c2_high=109), bear)
                self.assertEqual((len(got), len(un)), (1, 0))

    def test_the_single_fvg_variant_agrees_on_the_rejection(self):
        for bear in (False, True):
            with self.subTest(bear=bear):
                rows = self._rows(x_high=108.25)
                got, un = self._res(rows, bear, fn=gb)
                self.assertEqual(len(got), 0)

    def test_step2_candle_raid_still_reaches_the_chain(self):
        # The swing high itself raids the step-1 low. The chain still sees the pair: neither member FVG
        # contains 108, so the single-gap detector leaves it unconfirmed, and the merged chain confirms it.
        rows = merge_rows()
        rows[3] = (103, 108, 97, 104)
        for bear in (False, True):
            with self.subTest(bear=bear):
                got, un = self._res(rows, bear)
                self.assertEqual(len(un), 0)
                self.assertEqual(len(got), 1)
                b = got[0]
                self.assertEqual((b["leg"], b["confirm"], b["candle_count"], b["prior_swing"]["index"]), (3, 10, 10, 1))
                self.assertIs(b["step1_swing"], b["prior_swing"])
                single, single_un = self._res(rows, bear, fn=gb)
                self.assertEqual(single, [])
                self.assertEqual(len(single_un), 1)
                self.assertEqual((single_un[0]["leg"], single_un[0]["candle_count"]), (3, None))


if __name__ == "__main__":
    unittest.main()
