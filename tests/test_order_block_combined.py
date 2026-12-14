import os, sys, unittest
from ict_blocks.order_block_combined import order_blocks_combined as comb, DEFAULT_MAX_CONFIRM
from ict_blocks.order_block_2016 import ET
from tests.test_order_block_2016 import C, D, ts, rth_case

HTF = {"D": [D(low=100)]}
# run = candles 1,2 (bodies [101,110]); candle 3 sweeps the old low 100; candle 4 is gap candle 2;
# candle 5 is gap candle 3 (low 107 > high of candle 3 = 103, close 120 > zone top 110)
BASE = [(110, 121, 109, 120), (110, 111, 104, 105), (105, 106, 100, 101), (101, 103, 95, 102),
        (102, 108, 101, 107), (107, 125, 107, 120)]

def case(f=None, tail=None):
    """f fillers after the sweep that keep touching the zone with no gap, then gap candles 2 and 3."""
    rows = BASE[:4]
    if f is None:
        rows += BASE[4:]
    else:
        rows += [(102, 104, 101, 103)] * f + [(103, 108, 101, 107), (107, 125, 105, 120)]
    if tail:
        rows += tail
    return C(ts(10), rows)


class Combined(unittest.TestCase):
    def test_default_cap_is_20(self):
        self.assertEqual(DEFAULT_MAX_CONFIRM, 20)

    def test_basic_block(self):
        bl, un = comb(case(), HTF)
        self.assertEqual(len(bl), 1)
        b = bl[0]
        self.assertEqual((b["kind"], b["sweep"], b["run_start"], b["run_end"]), ("bull", 3, 1, 2))
        self.assertEqual((b["bottom"], b["top"]), (101, 110))
        self.assertEqual(b["flip"], 5)
        self.assertEqual(b["gap_c3"], 5)
        self.assertEqual(b["confirm"], 5)       # later of flip and gap candle 3
        self.assertEqual(b["mean_threshold"], 105.5)

    def test_no_gap_is_not_a_block(self):
        rows = BASE[:4] + [(102, 108, 101, 107), (107, 125, 101, 120)]   # candle 3 low 101 not above high 103... no gap
        bl, un = comb(C(ts(10), rows), HTF)
        self.assertEqual(len(bl), 0)
        self.assertEqual(len(un), 1)

    def test_gap_close_must_be_beyond_zone(self):
        rows = BASE[:4] + [(102, 108, 101, 107), (107, 125, 107, 110)]   # closes at the zone top, not beyond
        bl, un = comb(C(ts(10), rows), HTF)
        self.assertEqual(len(bl), 0)

    def test_gap_candle_3_must_come_after_sweep(self):
        # a gap whose candle 3 is the sweeping candle itself does not count
        rows = [(110, 121, 109, 120), (110, 111, 104, 105), (105, 106, 100, 101),
                (101, 103, 95, 102), (102, 104, 101, 103)]
        bl, un = comb(C(ts(10), rows), HTF)
        self.assertEqual(len(bl), 0)

    def test_cap_boundary(self):
        # gap candle 3 is at sweep + 2 + f - 1 + ... compute from the case: candle index 3 + f + 2
        ok = comb(case(f=18), HTF)[0]       # candle 3 at index 23 = sweep + 20: allowed
        self.assertEqual(len(ok), 1)
        self.assertEqual(ok[0]["confirm"], 3 + 20)
        late = comb(case(f=19), HTF)
        self.assertEqual(len(late[0]), 0)   # sweep + 21: too late
        self.assertEqual(len(late[1]), 1)
        self.assertEqual(len(comb(case(f=19), HTF, max_confirm=30)[0]), 1)   # cap is a parameter

    def test_bear_mirror(self):
        # old high 120, swept only by candle 3 (wick to 121)
        htf = {"D": [D(low=0, high=120)]}
        rows = [(110, 111, 99, 100), (100, 106, 99, 105), (105, 110, 104, 109),
                (109, 121, 108, 108), (108, 109, 102, 103), (103, 104, 92, 95)]
        # gap: candle 1=3 (low 108), candle 3=5 high 104 < 108 -> bearish gap; close 95 < zone bottom 100
        bl, un = comb(C(ts(10), rows), htf)
        self.assertEqual(len(bl), 1)
        self.assertEqual(bl[0]["kind"], "bear")
        self.assertEqual(bl[0]["confirm"], 5)

    def test_unconfirmed_sweep_is_not_a_block(self):
        bl, un = comb(C(ts(10), BASE[:4]), HTF)
        self.assertEqual((len(bl), len(un)), (0, 1))



# Case where the old low 100 was already taken overnight and everything trades below it.
# Candle 0 (08:45 ETH) is the overnight sweep; candle 3 (09:30) is the RTH "sweep". A confirmation that never trades
# back above 100 does not count; one that trades above it does. Runs as written and price-mirrored (p -> 300 - p).
def _thu(rows, mirror):
    rows = [(300 - o, 300 - l, 300 - h, 300 - c) for o, h, l, c in rows] if mirror else list(rows)
    htf = {"D": [D(low=1, high=200)]} if mirror else {"D": [D(low=100)]}
    return C(ts(8, 45), rows), htf

class ThursdayCase(unittest.TestCase):
    # run 0..2, zone [91, 96]; flip at 5; gap 4-5-6 closes above 96 but candle 6 stays under 100;
    # gap 5-6-7 confirms at 7, which trades above 100
    ROWS = [(96, 97, 94, 95), (95, 96, 92, 93), (93, 94, 90, 91), (91, 92, 88, 90),
            (90, 95, 89, 94), (94, 99, 93, 98), (98, 99.8, 96, 99)]

    def test_confirming_candle_must_trade_back_beyond_swept_level(self):
        for mirror in (False, True):
            with self.subTest(mirror=mirror):
                bl, un = comb(*_thu(self.ROWS, mirror))
                self.assertEqual((len(bl), len(un)), (0, 1))
                bl, un = comb(*_thu(self.ROWS + [(99.9, 100.5, 99.5, 100.2)], mirror))
                self.assertEqual([(b["kind"], b["sweep"], b["flip"], b["gap_c3"], b["confirm"]) for b in bl],
                                 [("bear" if mirror else "bull", 3, 5, 7, 7)])


class Candle2(unittest.TestCase):
    def test_bull_candle2_close_beyond_candle3_back_inside(self):
        rows = BASE[:4] + [(102, 115, 101, 114), (114, 116, 105, 108)]  # c2 closes 114 > top 110; c3 low 105 > 103, closes 108 inside
        bl, un = comb(C(ts(10), rows), HTF)
        self.assertEqual(len(bl), 1)
        self.assertEqual((bl[0]["flip"], bl[0]["gap_c3"], bl[0]["confirm"]), (4, 5, 5))

    def test_bear_candle2_close_beyond_candle3_back_inside(self):
        htf = {"D": [D(low=0, high=120)]}
        rows = [(110, 111, 99, 100), (100, 106, 99, 105), (105, 110, 104, 109),
                (109, 121, 108, 108), (108, 109, 96, 97), (97, 104, 95, 102)]
        bl, un = comb(C(ts(10), rows), htf)
        self.assertEqual(len(bl), 1)
        self.assertEqual((bl[0]["kind"], bl[0]["confirm"]), ("bear", 5))

if __name__ == "__main__":
    unittest.main()
