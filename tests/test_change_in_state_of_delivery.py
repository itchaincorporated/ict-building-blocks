import os, sys, unittest
from ict_blocks.change_in_state_of_delivery import changes_in_state_of_delivery as cisd, DEFAULT_MAX_TRIGGER, DEFAULT_MAX_LOOKBACK
from tests.test_order_block_2016 import C, D, ts

# Every test is written for the bullish case and runs twice: as written, and price-mirrored (p -> 300 - p),
# which swaps highs and lows, up and down closes, a swept low for a swept high, and bull for bear.
U0 = (104, 109, 103, 108)
R1 = (110, 111, 105, 106)
R2 = (106, 107, 102, 103)
SW = (103, 104, 95, 97)
T4 = (97, 111, 96, 109)     # high 111 trades through 110
BASE = [U0, R1, R2, SW, T4]
FILL = (97, 105, 96, 100)


class Bull(unittest.TestCase):
    MIRROR = False

    def p(self, x):
        return 300 - x if self.MIRROR else x

    def rows(self, rows):
        if not self.MIRROR:
            return list(rows)
        return [(300 - o, 300 - l, 300 - h, 300 - c) for o, h, l, c in rows]

    def htf(self, low):
        return {"D": [D(low=1, high=300 - low)]} if self.MIRROR else {"D": [D(low=low)]}

    @property
    def dir(self):
        return "bear" if self.MIRROR else "bull"

    def go(self, rows, low=100, start=None, **kw):
        cs = C(start if start is not None else ts(10), self.rows(rows))
        return cisd(cs, self.htf(low), **kw), cs

    def test_default_is_20(self):
        self.assertEqual(DEFAULT_MAX_TRIGGER, 20)

    def test_basic(self):
        r, cs = self.go(BASE)
        self.assertEqual(len(r), 1)
        m = r[0]
        self.assertEqual((m["direction"], m["sweep"]["index"], m["run"]["first_index"], m["run"]["last_index"],
                          m["run"]["open"], m["trigger_index"]), (self.dir, 3, 1, 3, self.p(110), 4))
        self.assertEqual(m["sweep"]["levels"][0]["price"], self.p(100))
        self.assertEqual(m["trigger_time"], cs[4][0])

    def test_wick_counts_close_not_needed(self):
        self.assertEqual(len(self.go(BASE[:4] + [(97, 110.25, 96, 99)])[0]), 1)

    def test_touch_does_not_trigger(self):
        self.assertEqual(self.go(BASE[:4] + [(97, 110, 96, 109)])[0], [])

    def test_no_sweep_no_cisd(self):
        self.assertEqual(self.go(BASE, low=90)[0], [])

    def test_sweeping_candle_cannot_trigger(self):
        self.assertEqual(self.go([U0, R1, R2, (103, 112, 95, 97)])[0], [])

    def test_sweep_candle_opposite_close_run_ends_before(self):
        r, _ = self.go([U0, R1, R2, (103, 104, 95, 103.5), (103, 111, 100, 108)])
        self.assertEqual((r[0]["run"]["first_index"], r[0]["run"]["last_index"], r[0]["run"]["open"]), (1, 2, self.p(110)))

    def test_opposite_candles_between_run_and_sweep(self):
        # run at 1-2 (first open 110), opposite-close candle 3, opposite-close sweeping candle 4 (Thursday 20:00 style)
        r, _ = self.go([U0, R1, R2, (103, 105, 101, 104), (104, 106, 95, 105), (105, 111, 103, 109)])
        self.assertEqual((r[0]["direction"], r[0]["run"]["first_index"], r[0]["run"]["last_index"], r[0]["run"]["open"],
                          r[0]["trigger_index"]), (self.dir, 1, 2, self.p(110), 5))

    def test_doji_between_run_and_sweep(self):
        r, _ = self.go([U0, R1, R2, (103, 105, 101, 103), (103, 106, 95, 103), (103, 111, 100, 109)])
        self.assertEqual((r[0]["run"]["first_index"], r[0]["run"]["open"], r[0]["trigger_index"]), (1, self.p(110), 5))

    def test_no_run_at_all_no_cisd(self):
        rows = [(100, 109, 100, 108), (104, 109, 103, 108), (108, 109, 95, 108), (108, 115, 100, 110)]
        self.assertEqual(self.go(rows)[0], [])

    def test_doji_ends_run_single_candle_run(self):
        r, _ = self.go([U0, R1, (106, 107, 102, 106), (106, 107, 95, 97), (97, 107, 96, 105)])
        self.assertEqual((r[0]["run"]["first_index"], r[0]["run"]["open"], r[0]["trigger_index"]), (3, self.p(106), 4))

    def test_trigger_20_ok_21_not(self):
        r, _ = self.go(BASE[:4] + [FILL] * 19 + [T4])
        self.assertEqual(r[0]["trigger_index"] - r[0]["sweep"]["index"], 20)
        self.assertEqual(self.go(BASE[:4] + [FILL] * 20 + [T4])[0], [])

    def test_lookback_default_is_20(self):
        self.assertEqual(DEFAULT_MAX_LOOKBACK, 20)

    def test_run_ending_20_before_sweep_ok_21_not(self):
        up, sw, tr = (104, 106, 103, 105), (104, 106, 95, 105), (105, 111, 103, 109)
        r, _ = self.go([U0, R1, R2] + [up] * 19 + [sw, tr])
        self.assertEqual(r[0]["sweep"]["index"] - r[0]["run"]["last_index"], 20)
        self.assertEqual(self.go([U0, R1, R2] + [up] * 20 + [sw, tr])[0], [])

    def test_trigger_must_trade_back_beyond_swept_level(self):
        # Thursday 09:30 style: ETH already below the low 100, run opens at 99.5 (below it), RTH re-sweep at 09:30.
        # 09:45 high 99.8 clears the run open but not the swept low: no CISD; 10:00 high 100.5 confirms it.
        rows = [(97, 101, 96, 99.5), (99.5, 99.6, 97, 98), (98, 98.5, 95, 96), (96, 99.8, 95.5, 99)]
        self.assertEqual(self.go(rows, start=ts(9))[0], [])
        r, _ = self.go(rows + [(99, 100.5, 98, 100.2)], start=ts(9))
        self.assertEqual((r[0]["sweep"]["session"], r[0]["run"]["open"], r[0]["trigger_index"]), ("RTH", self.p(99.5), 4))

    def test_fvg_flag(self):
        r, _ = self.go([U0, R1, R2, SW, (97, 109, 96, 108), (108, 112, 105, 111)])
        self.assertEqual((r[0]["trigger_index"], r[0]["fvg"]), (5, True))
        self.assertFalse(self.go(BASE)[0][0]["fvg"])

    def test_eth_counts(self):
        r, _ = self.go(BASE, start=ts(3))
        self.assertEqual(r[0]["sweep"]["session"], "ETH")

    def test_run_from_before_weekend(self):
        # Fri 16:15 opposite, Fri 16:30-16:45 run (first open 110), Sun 18:00 opposite-close sweep, Sun 18:15 trigger
        fri = [(ts(16, 15), *self.rows([U0])[0]), (ts(16, 30), *self.rows([R1])[0]), (ts(16, 45), *self.rows([R2])[0])]
        sun = [(ts(18, 0, 25), *self.rows([(103, 104, 95, 103.5)])[0]), (ts(18, 15, 25), *self.rows([(103, 111, 100, 108)])[0])]
        r = cisd(fri + sun, self.htf(100))
        self.assertEqual(len(r), 1)
        self.assertEqual((r[0]["direction"], r[0]["run"]["time"], r[0]["run"]["open"], r[0]["trigger_index"]),
                         (self.dir, ts(16, 30), self.p(110), 4))


class Bear(Bull):
    MIRROR = True


if __name__ == "__main__":
    unittest.main()
