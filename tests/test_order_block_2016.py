import os, sys, unittest, datetime as dt
from ict_blocks.order_block_2016 import (order_blocks_2016 as ob, is_eth, two_sweeps, htf_levels, last_run_before, zone, pick, ET)

def ts(h, m=0, day=23):
    return int(dt.datetime(2026, 10, day, h, m, tzinfo=ET).timestamp())

STEP = 900
def C(start, rows):
    """rows of (open, high, low, close) -> candles with 15m times from `start` (unix)."""
    return [(start + i * STEP, o, h, l, c) for i, (o, h, l, c) in enumerate(rows)]

def D(low, high=1000, end=None, time=None):
    """one daily htf candle that ended long before the chart (Thu 17:00 ET)."""
    e = end if end is not None else ts(17, 0, 22)
    return dict(time=time if time is not None else e - 86400, high=high, low=low, end=e)

# a quiet down run (open 110 -> close 105), then a sweep candle, then a confirming candle
def rth_case(sweep_low=95, conf_high=125):
    return C(ts(10), [(110, 121, 109, 120),     # 0 up-close (not the run)
                      (110, 111, 104, 105),     # 1 down
                      (105, 106, 100, 101),     # 2 down   run = 1,2: bodies [101, 110]
                      (101, 103, sweep_low, 102),   # 3 sweeps the old low 100 (wick)
                      (102, conf_high, 101, 120)])  # 4 high above run high 111 -> confirms

class Basics(unittest.TestCase):
    def test_eth_window(self):
        self.assertTrue(is_eth(ts(18, 0)))
        self.assertTrue(is_eth(ts(23, 45)))
        self.assertTrue(is_eth(ts(0, 0)))
        self.assertTrue(is_eth(ts(9, 15)))
        self.assertFalse(is_eth(ts(9, 30)))
        self.assertFalse(is_eth(ts(12, 0)))
        self.assertFalse(is_eth(ts(16, 45)))

    def test_two_sweeps(self):
        eth = [True, True, False, True, False]
        self.assertEqual(two_sweeps([0, 1, 2, 3, 4], eth), [0, 2])      # first ETH, first RTH
        self.assertEqual(two_sweeps([2, 3], eth), [2])                  # RTH sweep at 2 consumes: the ETH wick at 3 is not marked
        self.assertEqual(two_sweeps([3, 4], eth), [3, 4])
        self.assertEqual(two_sweeps([1], eth), [1])                     # only ETH so far
        self.assertEqual(two_sweeps([], eth), [])

    def test_lookback_and_completed_only(self):
        lst = [dict(time=i * 100, high=10 + i, low=i) for i in range(6)]   # candles 0..5, 5 is forming
        lv = htf_levels({"D": lst[:6]}, 5 * 100 + 1)       # at t=501: candles 0..4 completed? end of 4 = 500
        self.assertEqual({x["src_time"] for x in lv}, {c["time"] for c in lst[:5]})     # the forming candle 5 is excluded
        big = [dict(time=i * 100, high=10, low=0) for i in range(30)]
        lv = htf_levels({"D": big}, 29 * 100)               # 29 completed, only the last 20 count
        self.assertEqual(len({x["src_time"] for x in lv}), 20)
        lv = htf_levels({"M": big, "W": big}, 29 * 100)     # 3 monthly, 12 weekly
        self.assertEqual(sorted((x["tf"], x["src_time"]) for x in lv if x["side"] == "low" and x["tf"] == "M")[0][1], 26 * 100)
        self.assertEqual(len({x["src_time"] for x in lv if x["tf"] == "W"}), 12)

    def test_run_and_zone(self):
        cs = rth_case()
        self.assertEqual(last_run_before(cs, 3, "bull"), (1, 2))
        self.assertEqual(zone(cs, 1, 2, "bull"), (101, 110))
        self.assertEqual(last_run_before(cs, 3, "bull", single_candle=True), (2, 2))
        self.assertEqual(last_run_before(cs, 1, "bull"), None)

    def test_doji_ends_run(self):
        cs = C(ts(10), [(110, 111, 104, 105), (105, 106, 104, 105), (105, 106, 100, 101), (101, 103, 95, 102)])
        self.assertEqual(last_run_before(cs, 3, "bull"), (2, 2))        # candle 1 is a doji: run cannot reach candle 0

    def test_pick_lowest_low_then_body(self):
        a = dict(a=0, b=0, bottom=10, top=14, low=8, high=15)
        b = dict(a=1, b=1, bottom=10, top=20, low=8, high=21)   # same low, bigger body
        c = dict(a=2, b=2, bottom=10, top=12, low=9, high=13)
        self.assertEqual(pick([a, b, c], "bull"), b)
        d = dict(a=3, b=3, bottom=10, top=12, low=7, high=13)
        self.assertEqual(pick([a, b, c, d], "bull"), d)
        e = dict(a=0, b=0, bottom=10, top=14, low=8, high=30)
        f = dict(a=1, b=1, bottom=10, top=14, low=8, high=31)
        self.assertEqual(pick([e, f], "bear"), f)


class Blocks(unittest.TestCase):
    htf = {"D": [D(low=100)]}

    def test_bull_basic(self):
        bl, un = ob(rth_case(), self.htf)
        self.assertEqual((len(bl), len(un)), (1, 0))
        b = bl[0]
        self.assertEqual((b["kind"], b["sweep"], b["run_start"], b["run_end"], b["bottom"], b["top"], b["mean_threshold"],
                          b["run_high"], b["confirm"], b["session"]), ("bull", 3, 1, 2, 101, 110, 105.5, 111, 4, "RTH"))

    def test_wick_is_enough_close_beyond_not_needed(self):
        bl, _ = ob(rth_case(), self.htf)       # sweep candle closes 102, above the level 100
        self.assertEqual(len(bl), 1)

    def test_touch_is_not_a_sweep(self):
        bl, un = ob(rth_case(sweep_low=100), self.htf)
        self.assertEqual((len(bl), len(un)), (0, 0))

    def test_unconfirmed_is_not_a_block(self):
        bl, un = ob(rth_case(conf_high=111), self.htf)        # high equal to the run high: not strictly beyond
        self.assertEqual((len(bl), len(un)), (0, 1))
        self.assertIsNone(un[0]["confirm"])

    def test_confirmation_cap_counts_from_sweeping_candle(self):
        def case(gap):
            rows = [(110, 121, 109, 120), (110, 111, 104, 105), (105, 106, 100, 101), (101, 103, 95, 102)]
            rows += [(102, 110, 101, 105)] * (gap - 1) + [(102, 125, 101, 120)]
            return C(ts(10), rows)
        self.assertEqual(ob(case(10), self.htf)[0][0]["confirm"], 3 + 10)   # candle 10 after the sweep: allowed
        bl, un = ob(case(11), self.htf)                                     # candle 11: too late
        self.assertEqual((len(bl), len(un)), (0, 1))

    def test_sweeping_candle_cannot_confirm_itself(self):
        rows = [(110, 121, 109, 120), (110, 111, 104, 105), (105, 106, 100, 101), (101, 130, 95, 102)]   # sweep candle high 130
        bl, un = ob(C(ts(10), rows), self.htf)
        self.assertEqual((len(bl), len(un)), (0, 1))

    def test_not_adjacent_run(self):
        rows = [(110, 121, 109, 120), (110, 111, 104, 105),
                (105, 112, 104, 111), (111, 113, 108, 112),                  # two up candles between run and sweep
                (112, 113, 99, 112), (112, 125, 111, 120)]                  # sweep (low 99 < 100), confirm
        bl, _ = ob(C(ts(10), rows), self.htf)
        self.assertEqual((len(bl), bl[0]["run_start"], bl[0]["run_end"], bl[0]["confirm"]), (1, 1, 1, 5))

    def test_bear_mirror(self):
        htf = {"D": [D(low=0, high=200)]}
        rows = [(95, 96, 89, 90),            # 0 down-close (not the run)
                (100, 106, 99, 105),         # 1 up  \ run 1,2: bodies [100, 109]
                (105, 110, 104, 109),        # 2 up  /
                (109, 205, 108, 108),        # 3 wick above the old high 200
                (108, 109, 90, 95)]          # 4 low 90 below the run low 99 -> confirms
        bl, _ = ob(C(ts(10), rows), htf)
        self.assertEqual(len(bl), 1)
        b = bl[0]
        self.assertEqual((b["kind"], b["run_start"], b["run_end"], b["bottom"], b["top"], b["mean_threshold"], b["run_low"], b["confirm"]),
                         ("bear", 1, 2, 100, 109, 104.5, 99, 4))

    def test_single_candle_mode(self):
        bl, _ = ob(rth_case(), self.htf, single_candle=True)
        self.assertEqual((bl[0]["run_start"], bl[0]["run_end"], bl[0]["bottom"], bl[0]["top"]), (2, 2, 101, 105))

    def test_forming_htf_candle_is_not_a_level(self):
        forming = dict(time=ts(18, 0, 22), high=1000, low=100, end=None)
        bl, un = ob(rth_case(), {"D": [forming]})
        self.assertEqual((len(bl), len(un)), (0, 0))

    def test_htf_candle_ending_after_the_sweep_is_not_a_level(self):
        late = D(low=100, end=ts(10, 30))          # completes after the sweep at 10:45? ends 10:30 -> sweep candle at 10:45 sees it
        bl, _ = ob(rth_case(), {"D": [late]})
        self.assertEqual(len(bl), 1)
        late = D(low=100, end=ts(11, 0))           # ends 11:00, after the 10:45 sweep: not a level yet
        bl, un = ob(rth_case(), {"D": [late]})
        self.assertEqual((len(bl), len(un)), (0, 0))

    def test_resting_only_earlier_sweep_consumes(self):
        rows = [(120, 121, 109, 110), (110, 111, 104, 105), (105, 106, 100, 101), (101, 103, 95, 102),   # first RTH sweep
                (102, 125, 101, 120), (120, 121, 110, 112),
                (112, 113, 99, 100), (100, 125, 99.5, 120)]                                          # second wick below 100
        bl, un = ob(C(ts(10), rows), self.htf)
        self.assertEqual([b["sweep"] for b in bl], [3])        # only the first RTH sweep is marked

    def test_eth_sweep_marked_and_does_not_consume_rth(self):
        rows = [(110, 121, 109, 120), (110, 111, 104, 105), (105, 106, 100, 101),      # 08:30 08:45 09:00
                (101, 103, 95, 102),                                                   # 09:15 ETH sweep
                (102, 125, 101, 120),                                                  # 09:30 confirms
                (120, 121, 110, 112), (112, 113, 99, 100), (100, 125, 99.5, 120)]      # 09:45 10:00 (RTH sweep) 10:15
        bl, _ = ob(C(ts(8, 30), rows), self.htf)
        self.assertEqual([(b["sweep"], b["session"]) for b in bl], [(3, "ETH"), (6, "RTH")])

    def test_second_eth_sweep_is_not_marked(self):
        rows = [(110, 121, 109, 120), (110, 111, 104, 105), (105, 106, 100, 101), (101, 103, 95, 102),   # 06:45 ETH sweep
                (102, 125, 101, 120), (120, 121, 110, 112), (112, 113, 99, 100), (100, 125, 99.5, 120)]   # 07:30 ETH wick again
        bl, _ = ob(C(ts(6, 0), rows), self.htf)
        self.assertEqual([(b["sweep"], b["session"]) for b in bl], [(3, "ETH")])

    def test_rth_sweep_consumes_for_later_eth(self):
        # RTH sweep Thursday 10:45 ET, then an ETH wick below the level Thursday evening: not marked
        cs = rth_case()
        bl, _ = ob(cs, self.htf)
        self.assertEqual([b["session"] for b in bl], ["RTH"])
        more = C(ts(18, 0), [(120, 121, 109, 110), (110, 111, 104, 105), (105, 106, 100, 101), (101, 103, 95, 102), (102, 125, 101, 120)])
        bl, _ = ob(cs + more, self.htf)
        self.assertEqual([b["session"] for b in bl], ["RTH"])

    def test_prior_bars_tell_if_level_was_already_taken(self):
        prior = [(ts(9, 0), 130, 90)]       # earlier bar already traded below 100 in RTH? 09:00 is ETH
        bl, _ = ob(rth_case(), self.htf, prior_bars=prior)
        self.assertEqual([b["session"] for b in bl], ["RTH"])       # ETH wick before: RTH sweep still marked
        prior = [(ts(9, 45), 130, 90)]      # RTH bar already took it out
        bl, un = ob(rth_case(), self.htf, prior_bars=prior)
        self.assertEqual((len(bl), len(un)), (0, 0))

    def test_tick_grid(self):
        cs = rth_case(sweep_low=99.9999)
        bl, _ = ob(cs, {"D": [D(low=100)]}, tick=0.25)       # float noise: 99.9999 is the same tick as 100
        self.assertEqual(len(bl), 0)


class SweepCloseDoesNotMatter(unittest.TestCase):
    """A sweep is any trade beyond the level. Where the sweeping candle closes (beyond the level, on it, or back inside) changes nothing."""
    def check(self, close):
        cs = rth_case()
        t, o, h, l, _ = cs[3]
        cs[3] = (t, o, h, l, close)
        bl, un = ob(cs, {"D": [D(100)]})
        self.assertEqual((len(bl), len(un)), (1, 0))
        self.assertEqual(bl[0]["sweep"], 3)

    def test_closes_beyond_the_level(self):
        self.check(98)

    def test_closes_exactly_on_the_level(self):
        self.check(100)

    def test_closes_back_inside(self):
        self.check(102)



# Case where the old low 100 was already taken overnight and everything trades below it.
# Candle 0 (08:45 ETH) is the overnight sweep; candle 3 (09:30) is the RTH "sweep". A confirmation that never trades
# back above 100 does not count; one that trades above it does. Runs as written and price-mirrored (p -> 300 - p).
def _thu(rows, mirror):
    rows = [(300 - o, 300 - l, 300 - h, 300 - c) for o, h, l, c in rows] if mirror else list(rows)
    htf = {"D": [D(low=1, high=200)]} if mirror else {"D": [D(low=100)]}
    return C(ts(8, 45), rows), htf

class ThursdayCase(unittest.TestCase):
    # run 0..2 (high 97); candle 4 trades above 97 but not above 100; candle 5 does
    ROWS = [(96, 97, 94, 95), (95, 96, 92, 93), (93, 94, 90, 91), (91, 92, 88, 90), (90, 98, 89, 97)]

    def test_confirming_candle_must_trade_back_beyond_swept_level(self):
        for mirror in (False, True):
            with self.subTest(mirror=mirror):
                bl, un = ob(*_thu(self.ROWS, mirror))
                self.assertEqual((len(bl), len(un)), (0, 1))
                bl, un = ob(*_thu(self.ROWS + [(97, 100, 96, 99)], mirror))       # a touch is not enough
                self.assertEqual(len(bl), 0)
                bl, un = ob(*_thu(self.ROWS + [(97, 100.5, 96, 100)], mirror))
                self.assertEqual([(b["kind"], b["sweep"], b["session"], b["confirm"]) for b in bl],
                                 [("bear" if mirror else "bull", 3, "RTH", 5)])


if __name__ == "__main__":
    unittest.main()
