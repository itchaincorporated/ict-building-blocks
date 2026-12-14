import os, sys, unittest
from ict_blocks.volume_imbalance import volume_imbalances as VI


def K(rows):  # rows of (open, high, low, close)
    return [(i, *r) for i, r in enumerate(rows)]

UP1 = (10, 12, 9, 11)        # body [10, 11]
UP2 = (12, 14, 10.5, 13)     # body [12, 13], wick overlaps candle 1: bull VI [11, 12]
HOLD = (12.5, 13, 12, 12.5)  # stays above 11, never fills


class T(unittest.TestCase):
    def test_bull_basic_wicks_overlap(self):
        v = VI(K([UP1, UP2]))
        self.assertEqual([(x["kind"], x["bottom"], x["top"], x["index"], x["state"]) for x in v], [("bull", 11, 12, 1, "resting")])
        self.assertNotIn("mid", v[0])

    def test_wicks_dont_matter_no_overlap(self):
        v = VI(K([UP1, (13, 15, 12.5, 14)]))   # candle 2 low 12.5 above candle 1 high 12
        self.assertEqual([(x["bottom"], x["top"]) for x in v], [(11, 13)])

    def test_bear_mirror(self):
        v = VI(K([(20, 21, 18, 19), (17, 19.5, 15, 16)]))  # body [19,20] then [16,17]
        self.assertEqual([(x["kind"], x["bottom"], x["top"]) for x in v], [("bear", 17, 19)])

    def test_colours_dont_matter(self):
        down1 = (11, 12, 9, 10)          # body [10,11], red
        down2 = (13, 14, 11.5, 12)       # body [12,13], red
        self.assertEqual([(x["kind"], x["bottom"], x["top"]) for x in VI(K([down1, down2]))], [("bull", 11, 12)])

    def test_body_edges_not_open_close(self):
        # red candle 1 (body [10,11]) then green candle 2 opening at 10.5 inside it: no VI
        self.assertEqual(VI(K([(11, 12, 9, 10), (10.5, 13, 10, 12.5)])), [])

    def test_one_tick_counts_touch_does_not(self):
        self.assertEqual(len(VI(K([UP1, (11.25, 13, 11, 12)]), tick=0.25)), 1)
        self.assertEqual(VI(K([UP1, (11, 13, 10.5, 12)]), tick=0.25), [])         # bodies touch at 11
        self.assertEqual(VI(K([UP1, (11.1 + 0.2 - 0.3, 13, 10.5, 12)]), tick=0.1), [])  # float noise is a touch

    def test_time_gap_is_opening_gap(self):
        cs = [(0, *UP1), (3600, *UP2)]
        self.assertEqual(VI(cs, step=60), [])
        self.assertEqual(len(VI([(0, *UP1), (60, *UP2)], step=60)), 1)
        self.assertEqual(len(VI(cs)), 1)   # no step given: caller's responsibility

    def test_daily_gap_counts_intraday_break_does_not(self):
        D = 86400
        fri, mon = 4 * D, 7 * D                       # Friday then Monday daily candles: 3 days apart
        self.assertEqual(len(VI([(fri, *UP1), (mon, *UP2)], step=D)), 1)            # daily: weekend gap is still a VI
        self.assertEqual(len(VI([(0, *UP1), (7 * D, *UP2)], step=7 * D)), 1)        # weekly too
        self.assertEqual(VI([(0, *UP1), (3600 * 4, *UP2)], step=60), [])            # 1m across a break: opening gap
        self.assertEqual(VI([(0, *UP1), (3600 * 2, *UP2)], step=3600), [])          # 1h across the daily break
        self.assertEqual(len(VI([(0, *UP1), (3600, *UP2)], step=3600)), 1)          # 1h back to back

    def test_fill_needs_close_strictly_beyond_far_edge(self):
        base = [UP1, UP2]
        self.assertEqual(VI(K(base + [(12, 12.5, 9, 11.5)]))[0]["state"], "resting")   # wick through, close inside
        self.assertEqual(VI(K(base + [(12, 12.5, 10, 11)]))[0]["state"], "resting")    # close AT far edge
        v = VI(K(base + [(12, 12.5, 10, 11.5), (11.5, 11.75, 10, 10.75)]))[0]
        self.assertEqual((v["state"], v["filled_index"], v["filled_time"]), ("filled", 3, 3))
        self.assertEqual(VI(K(base + [(13, 15, 12.5, 14)]))[0]["state"], "resting")    # close beyond NEAR side

    def test_bear_fill(self):
        rows = [(20, 21, 18, 19), (17, 19.5, 15, 16), (16, 22, 15, 19), (19, 20, 18, 19.25)]
        v = VI(K(rows))[0]
        self.assertEqual((v["state"], v["filled_index"]), ("filled", 3))   # 19 = edge, 19.25 beyond

    def test_candle2_cannot_fill_its_own_vi(self):
        self.assertEqual(VI(K([UP1, UP2]))[0]["filled_index"], None)

    def test_no_expiry(self):
        base = [UP1, UP2]
        fill = (11, 11, 9, 10)
        first = lambda rows: [x for x in VI(K(rows)) if x["index"] == 1]   # the VI of candles 0-1 only
        self.assertEqual(first(base + [HOLD] * 500)[0]["state"], "resting")           # never dropped
        self.assertEqual(first(base + [HOLD] * 500 + [fill])[0]["filled_index"], 502)  # fills any time later
        self.assertNotIn("last_index", first(base)[0])

    def test_dict_candles(self):
        cs = [{"time": i, "open": o, "high": h, "low": l, "close": c} for i, (o, h, l, c) in enumerate([UP1, UP2])]
        self.assertEqual(len(VI(cs)), 1)

    def test_too_few(self):
        self.assertEqual(VI(K([UP1])), [])


if __name__ == "__main__":
    unittest.main()
