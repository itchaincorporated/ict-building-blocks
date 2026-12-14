import os, sys, unittest
from ict_blocks.market_structure_shift import market_structure_shifts as mss, DEFAULT_MAX_BREAK
from tests.test_order_block_2016 import C, D, ts

HTF = {"D": [D(low=100)]}
# swing high at candle 1 (high 106) confirmed at candle 2; candle 3 sweeps the daily low 100;
# candle 4 closes 109 above 106 (break); candle 5 low 106 > candle 3 high 103: bullish gap c1=3,c2=4,c3=5.
R0 = (101, 102, 100, 101)
SH = (101, 106, 100, 105)
R2 = (105, 105, 101, 102)
SWEEP = (102, 103, 95, 101)
B4 = (101, 110, 100, 109)
G5 = (109, 112, 106, 111)
BASE = [R0, SH, R2, SWEEP, B4, G5]
FILL = (101, 103, 100, 102)

def case(rows=None, f=0):
    rows = list(rows or BASE)
    if f:
        rows = rows[:4] + [FILL] * f + rows[4:]
    return C(ts(10), rows)


class MSS(unittest.TestCase):
    def test_default_is_20(self):
        self.assertEqual(DEFAULT_MAX_BREAK, 20)

    def test_basic_bullish(self):
        r = mss(case(), HTF)
        self.assertEqual(len(r), 1)
        m = r[0]
        self.assertEqual((m["direction"], m["sweep"]["index"], m["swing"]["index"], m["swing"]["price"], m["break_index"]),
                         ("bull", 3, 1, 106, 4))
        self.assertEqual(m["sweep"]["levels"][0]["price"], 100)
        self.assertEqual(m["sweep"]["session"], "RTH")
        self.assertTrue(m["fvg"])
        self.assertEqual(m["break_time"], case()[4][0])

    def test_no_sweep_no_mss(self):
        r = mss(case(), {"D": [D(low=90)]})
        self.assertEqual(r, [])

    def test_wick_through_does_not_break(self):
        rows = BASE[:4] + [(101, 110, 100, 105.5)]
        self.assertEqual(mss(case(rows), HTF), [])

    def test_close_equal_does_not_break(self):
        rows = BASE[:4] + [(101, 110, 100, 106)]
        self.assertEqual(mss(case(rows), HTF), [])

    def test_no_fvg_still_mss(self):
        rows = BASE[:4] + [(101, 110, 100, 109), (109, 110, 102, 108)]
        r = mss(case(rows), HTF)
        self.assertEqual(len(r), 1)
        self.assertFalse(r[0]["fvg"])
        self.assertIsNone(r[0]["gap"])

    def test_break_on_candle_20_ok_21_not(self):
        r = mss(case(f=19), HTF)   # break candle = sweep + 20
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["break_index"] - r[0]["sweep"]["index"], 20)
        self.assertEqual(mss(case(f=20), HTF), [])

    def test_custom_cap(self):
        self.assertEqual(mss(case(f=3), HTF, max_break=3), [])
        self.assertEqual(len(mss(case(f=3), HTF, max_break=4)), 1)

    def test_swing_must_be_confirmed_before_sweep(self):
        # candle 2 is the sweep and is also the candle that would confirm the swing at candle 1
        rows = [R0, SH, (105, 105, 95, 101), B4, G5]
        self.assertEqual(mss(case(rows), HTF), [])

    def test_sweeping_candle_cannot_break(self):
        rows = BASE[:3] + [(102, 108, 95, 107)]
        self.assertEqual(mss(case(rows), HTF), [])
        r = mss(case(rows + [(107, 109, 104, 108)]), HTF)
        self.assertEqual((len(r), r[0]["break_index"]), (1, 4))

    def test_most_recent_swing_used(self):
        # two swing highs 106 (candle 1) and 104 (candle 3); most recent (104) is the one broken
        rows = [R0, SH, (105, 103, 101, 102), (102, 104, 101, 103), (103, 103, 101, 102), (102, 103, 95, 101), (101, 105, 100, 104.5)]
        r = mss(case(rows), HTF)
        self.assertEqual(len(r), 1)
        self.assertEqual((r[0]["swing"]["index"], r[0]["swing"]["price"], r[0]["break_index"]), (3, 104, 6))

    def test_bearish_mirror(self):
        htf = {"D": [D(low=1, high=110)]}
        rows = [(105, 106, 104, 105), (105, 106, 100, 101), (101, 105, 102, 104), (104, 112, 103, 105),
                (105, 106, 96, 97), (97, 100, 90, 92)]
        r = mss(case(rows), htf)
        self.assertEqual(len(r), 1)
        m = r[0]
        self.assertEqual((m["direction"], m["sweep"]["index"], m["swing"]["price"], m["break_index"]), ("bear", 3, 100, 4))
        self.assertTrue(m["fvg"])

    def test_eth_sweep_counts(self):
        r = mss(C(ts(3), BASE), HTF)
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["sweep"]["session"], "ETH")



# Case where the old low 100 was already taken overnight and everything trades below it.
# Candle 0 (08:45 ETH) is the overnight sweep; candle 3 (09:30) is the RTH "sweep". A confirmation that never trades
# back above 100 does not count; one that trades above it does. Runs as written and price-mirrored (p -> 300 - p).
def _thu(rows, mirror):
    rows = [(300 - o, 300 - l, 300 - h, 300 - c) for o, h, l, c in rows] if mirror else list(rows)
    htf = {"D": [D(low=1, high=200)]} if mirror else {"D": [D(low=100)]}
    return C(ts(8, 45), rows), htf

class ThursdayCase(unittest.TestCase):
    ROWS = [(92, 93, 91, 92), (92, 96, 91, 95), (95, 95, 92, 93), (93, 94, 88, 92), (92, 99.5, 91, 97)]

    def test_break_must_trade_back_beyond_swept_level(self):
        for mirror in (False, True):
            with self.subTest(mirror=mirror):
                self.assertEqual(mss(*_thu(self.ROWS, mirror)), [])                         # closes above 96, high 99.5
                self.assertEqual(mss(*_thu(self.ROWS + [(97, 100, 96, 99)], mirror)), [])   # a touch of 100 is not enough
                r = mss(*_thu(self.ROWS + [(97, 100.5, 96, 100.2)], mirror))
                self.assertEqual([(m["direction"], m["sweep"]["index"], m["sweep"]["session"], m["break_index"]) for m in r],
                                 [("bear" if mirror else "bull", 3, "RTH", 5)])


if __name__ == "__main__":
    unittest.main()
