import os, sys, unittest
from ict_blocks.breaker import breakers as brk, DEFAULT_MAX_CONFIRM
from tests.test_order_block_2016 import C, D, ts

HTF = {"D": [D(low=100)]}
# 0..2 build a swing high at candle 1 (up-close, range 100-106), confirmed at candle 2; candle 3 sweeps the old low 100;
# bullish gap c1=3, c2=4, c3=5: zone 103-107 (candle 3 high 103, candle 5 low 107) contains the breaker high 106.
R0 = (101, 102, 100, 101)
BRK = (101, 106, 100, 105)
R2 = (105, 105, 101, 102)
SWEEP = (102, 103, 95, 101)
G2 = (101, 110, 100, 109)
G3 = (109, 112, 107, 111)
BASE = [R0, BRK, R2, SWEEP, G2, G3]

def case(rows=None, f=0):
    rows = list(rows or BASE)
    if f:
        rows = rows[:4] + [(101, 103, 100, 102)] * f + rows[4:]
    return C(ts(10), rows)


class Breaker(unittest.TestCase):
    def test_default_cap_is_60(self):
        self.assertEqual(DEFAULT_MAX_CONFIRM, 60)   # the trader's choice

    def test_basic_bullish(self):
        bl, un = brk(case(), HTF)
        self.assertEqual((len(bl), len(un)), (1, 0))
        b = bl[0]
        self.assertEqual((b["kind"], b["sweep"], b["candle"], b["confirm"]), ("bull", 3, 1, 5))
        self.assertEqual((b["bottom"], b["top"], b["mean_threshold"]), (100, 106, 103))
        self.assertEqual((b["gap"]["bottom"], b["gap"]["top"]), (103, 107))
        self.assertEqual(b["session"], "RTH")

    def test_sweeping_candle_may_be_gap_candle_1_but_not_an_earlier_candle(self):
        # gap c1 = candle 2 (before the sweeping candle 3): does not count
        rows = [R0, BRK, R2, (102, 104, 95, 103), (106, 115, 106, 114)]
        bl, un = brk(case(rows), HTF)
        self.assertEqual((len(bl), len(un)), (0, 1))

    # Gap must go through the breaker candle (trader's choice): the gap's zone contains the breaker high
    # (bear: low), edge included. Closing beyond the breaker candle is no longer required or sufficient.
    def _gap_case(self, rows, bear=False):
        if bear:
            return brk(C(ts(10), [(300 - o, 300 - l, 300 - h, 300 - c) for o, h, l, c in rows]),
                       {"D": [D(low=1, high=200)]})
        return brk(case(rows), HTF)

    def _both(self, rows, want):
        for bear in (False, True):
            with self.subTest(bear=bear):
                bl, un = self._gap_case(rows, bear)
                self.assertEqual(len(bl), want)
                if want:
                    self.assertEqual((bl[0]["kind"], bl[0]["confirm"]), ("bear" if bear else "bull", 5))
                    lvl = bl[0]["bottom"] if bear else bl[0]["top"]
                    self.assertTrue(bl[0]["gap"]["bottom"] <= lvl <= bl[0]["gap"]["top"])
                else:
                    self.assertEqual(len(un), 1)

    def test_gap_containing_the_breaker_high_confirms(self):
        self._both(BASE, 1)                                         # gap 103-107 contains 106

    def test_gap_entirely_below_the_high_does_not_confirm(self):
        self._both(BASE[:4] + [G2, (109, 112, 105, 111)], 0)       # gap 103-105, though both candles close above 106

    def test_gap_entirely_above_the_high_does_not_confirm(self):
        rows = BASE[:3] + [(102, 106.5, 95, 101), G2, G3]          # gap 106.5-107 sits above 106
        self._both(rows, 0)

    def test_gap_bottom_exactly_at_the_high_counts(self):
        self._both(BASE[:3] + [(102, 106, 95, 101), G2, G3], 1)    # gap 106-107

    def test_gap_top_exactly_at_the_high_counts(self):
        self._both(BASE[:4] + [G2, (109, 112, 106, 111)], 1)       # gap 103-106

    def test_vi_extended_zone_containing_the_high_counts(self):
        # wick gap 103-105 is below 106; the 2-3 volume imbalance (body 104 -> 106.5) extends the top to 106.5
        rows = BASE[:4] + [(101, 110, 100, 104), (106.5, 112, 105, 111)]
        for bear in (False, True):
            with self.subTest(bear=bear):
                bl, un = self._gap_case(rows, bear)
                self.assertEqual(len(bl), 1)
                g = bl[0]["gap"]
                self.assertEqual((g["core_bottom"], g["core_top"], g["bottom"], g["top"]),
                                 (195, 197, 193.5, 197) if bear else (103, 105, 103, 106.5))

    def test_plain_close_without_gap_does_not_confirm(self):
        rows = BASE[:4] + [G2, (109, 112, 103, 111)]   # low 103 is not above high 103: no gap
        bl, un = brk(case(rows), HTF)
        self.assertEqual((len(bl), len(un)), (0, 1))

    def test_any_colour_is_a_breaker_full_range(self):
        # no colour requirement: a down-close or doji swing candle is the breaker candle, full range
        for name, cand in (("down", (105, 106, 100, 101)), ("doji", (103, 106, 100, 103))):
            with self.subTest(name):
                bl, un = brk(case([R0, cand, R2] + BASE[3:]), HTF)
                self.assertEqual([(b["candle"], b["bottom"], b["top"], b["confirm"]) for b in bl], [(1, 100, 106, 5)])

    def test_up_close_bearish_breaker_candle_accepted(self):
        htf = {"D": [D(low=0, high=120)]}
        rows = [(110, 112, 108, 109), (101, 106, 100, 105), (101, 104, 101, 103), (103, 125, 102, 104),
                (104, 105, 95, 96), (96, 100, 90, 92)]           # swing-low candle 1 closes UP (101 -> 105)
        bl, un = brk(case(rows), htf)
        self.assertEqual([(b["kind"], b["candle"], b["bottom"], b["top"], b["confirm"]) for b in bl],
                         [("bear", 1, 100, 106, 5)])

    def test_no_step_back_to_an_earlier_swing(self):
        # the latest swing is the breaker candle even when an earlier swing exists; no step back
        rows = [R0, (101, 108, 100, 107), (107, 107, 101, 102), (102, 105, 101, 103), (104, 106, 101, 102),
                (102, 104, 101, 103), (102, 103, 95, 101), (101, 110, 100, 109), (109, 112, 106, 111)]
        bl, un = brk(case(rows), HTF)
        self.assertEqual([b["candle"] for b in bl + un], [4])

    def test_swing_must_be_confirmed_before_the_sweeping_candle(self):
        # the sweeping candle (index 2) is the one that confirms the swing at candle 1: not allowed
        rows = [R0, BRK, (105, 105, 95, 101), G2, G3]
        self.assertEqual(tuple(map(len, brk(case(rows), HTF))), (0, 0))

    def test_swing_must_come_after_the_levels_source_candle_ended(self):
        htf = {"D": [D(low=100, end=ts(10, 30))]}     # the level's candle ends 10:30; the swing candle opens 10:15
        self.assertEqual(tuple(map(len, brk(case(), htf))), (0, 0))

    def test_cap_boundary(self):
        ok = brk(case(f=58), HTF)[0]               # candle 3 at index 63 = sweep + 60
        self.assertEqual((len(ok), ok[0]["confirm"]), (1, 63))
        late = brk(case(f=59), HTF)
        self.assertEqual((len(late[0]), len(late[1])), (0, 1))
        self.assertEqual(len(brk(case(f=59), HTF, max_confirm=70)[0]), 1)
        self.assertEqual(len(brk(case(f=19), HTF, max_confirm=20)[0]), 0)   # the old 20 cap still selectable

    def test_confirming_gap_obeys_time_gap_rule(self):
        # gap candle 3 opens after a weekend-sized hole: no FVG, so no confirmation
        cs = case()
        moved = (cs[5][0] + 2 * 86400, *cs[5][1:])
        bl, un = brk(cs[:5] + [moved], HTF, step=900)
        self.assertEqual((len(bl), len(un)), (0, 1))

    def test_earliest_gap_confirms(self):
        rows = BASE + [(111, 120, 111, 119), (119, 125, 118, 124)]
        bl, un = brk(case(rows), HTF)
        self.assertEqual((len(bl), bl[0]["confirm"]), (1, 5))

    def test_bear_mirror(self):
        htf = {"D": [D(low=0, high=120)]}
        rows = [(110, 112, 108, 109), (105, 106, 100, 101), (101, 104, 101, 103), (103, 125, 102, 104),
                (104, 105, 95, 96), (96, 99.5, 90, 92)]   # gap 99.5-102 contains the breaker low 100
        bl, un = brk(case(rows), htf)
        self.assertEqual((len(bl), len(un)), (1, 0))
        b = bl[0]
        self.assertEqual((b["kind"], b["candle"], b["sweep"], b["confirm"]), ("bear", 1, 3, 5))
        self.assertEqual((b["bottom"], b["top"]), (100, 106))

    def test_no_sweep_no_breaker(self):
        rows = [R0, BRK, R2, (102, 103, 101, 102), G2, G3]
        self.assertEqual(tuple(map(len, brk(case(rows), HTF))), (0, 0))


class SweepCloseDoesNotMatter(unittest.TestCase):
    """A sweep is any trade beyond the level. Where the sweeping candle closes (beyond the level, on it, or back inside) changes nothing."""
    def check(self, close):
        rows = list(BASE)
        rows[3] = (102, 103, 95, close)
        bl, un = brk(case(rows), HTF)
        self.assertEqual((len(bl), len(un)), (1, 0))
        self.assertEqual(bl[0]["sweep"], 3)

    def test_closes_beyond_the_level(self):
        self.check(98)

    def test_closes_exactly_on_the_level(self):
        self.check(100)

    def test_closes_back_inside(self):
        self.check(101)



# Case where the old low 100 was already taken overnight and everything trades below it.
# Candle 0 (08:45 ETH) is the overnight sweep; candle 3 (09:30) is the RTH "sweep". A confirmation that never trades
# back above 100 does not count; one that trades above it does. Runs as written and price-mirrored (p -> 300 - p).
def _thu(rows, mirror):
    rows = [(300 - o, 300 - l, 300 - h, 300 - c) for o, h, l, c in rows] if mirror else list(rows)
    htf = {"D": [D(low=1, high=200)]} if mirror else {"D": [D(low=100)]}
    return C(ts(8, 45), rows), htf

class ThursdayCase(unittest.TestCase):
    # breaker candle 1 (up-close, high 96); gap 3-4-5 (zone 94-96.5) contains 96 but candle 3 of the gap stays under 100
    ROWS = [(92, 93, 91, 92), (92, 96, 91, 95), (95, 95, 92, 93), (93, 94, 88, 92), (92, 99, 91, 98)]

    def test_confirming_candle_must_trade_back_beyond_swept_level(self):
        for mirror in (False, True):
            with self.subTest(mirror=mirror):
                bl, un = brk(*_thu(self.ROWS + [(98, 99.8, 96.5, 99)], mirror))
                self.assertEqual((len(bl), len(un)), (0, 1))
                bl, un = brk(*_thu(self.ROWS + [(98, 100.5, 96.5, 100.2)], mirror))
                self.assertEqual([(b["kind"], b["sweep"], b["candle"], b["confirm"]) for b in bl],
                                 [("bear" if mirror else "bull", 3, 1, 5)])

    def test_candle_2_alone_trading_back_confirms(self):
        rows = self.ROWS[:4] + [(92, 100.5, 91, 98), (98, 99.8, 96.5, 99)]   # only gap candle 2 trades above 100
        for mirror in (False, True):
            with self.subTest(mirror=mirror):
                bl, un = brk(*_thu(rows, mirror))
                self.assertEqual([(b["kind"], b["confirm"]) for b in bl], [("bear" if mirror else "bull", 5)])

    def test_neither_gap_candle_trading_back_does_not_confirm(self):
        rows = self.ROWS + [(98, 99.8, 96.5, 99)]   # gap candles 2 (high 99) and 3 (high 99.8) both stay under 100
        for mirror in (False, True):
            with self.subTest(mirror=mirror):
                self.assertEqual(tuple(map(len, brk(*_thu(rows, mirror)))), (0, 1))


if __name__ == "__main__":
    unittest.main()
