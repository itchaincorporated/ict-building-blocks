import os, sys, unittest, datetime as dt
from zoneinfo import ZoneInfo
from ict_blocks import draw_on_liquidity as DL

ET = ZoneInfo("America/New_York")
def t18(y, m, d):  # 18:00 ET open of a CME day
    return int(dt.datetime(y, m, d, 18, tzinfo=ET).timestamp())
def day(i):  # consecutive calendar days from 2026-09-01 (weekends ignored in synthetic data)
    return t18(2026, 9, 1) + i * 86400
def D(rows):  # rows (open, high, low, close)
    return [dict(time=day(i), open=o, high=h, low=l, close=c) for i, (o, h, l, c) in enumerate(rows)]


class Terminal(unittest.TestCase):
    def test_candidates_previous_day_and_swing(self):
        d = D([(100, 105, 95, 100), (100, 120, 99, 110), (110, 112, 100, 105), (105, 108, 101, 106), (106, 107, 102, 104)])
        c = DL.terminal_candidates(d, [], [], 5, 0.25)
        types = {(x["type"], x["price"]) for x in c}
        self.assertIn(("previous day high", 107), types)
        self.assertIn(("daily swing high", 120), types)
        self.assertTrue(all(x["execution_tf"] == "1h" for x in c if x["timeframe"] == "D"))

    def test_taken_swing_not_candidate(self):
        d = D([(100, 105, 95, 100), (100, 120, 99, 110), (110, 112, 100, 105), (105, 121, 101, 106), (106, 107, 102, 104)])
        self.assertNotIn(("daily swing high", 120), {(x["type"], x["price"]) for x in DL.terminal_candidates(d, [], [], 5, 0.25)})


class Reach(unittest.TestCase):
    def C(self, t, h, l):
        return dict(time=t, open=l, high=h, low=l, close=h)

    def test_level_strictly_beyond(self):
        c = dict(kind="level", side="high", price=110)
        self.assertIsNone(DL._reach(c, [self.C(0, 110, 100)], 0, 10, 0.25))
        self.assertEqual(DL._reach(c, [self.C(0, 110, 100), self.C(5, 110.25, 100)], 0, 10, 0.25), 5)

    def test_open_on_touch_and_zone_on_first_trade_in(self):
        self.assertEqual(DL._reach(dict(kind="open", side="low", price=100), [self.C(0, 110, 100)], 0, 10, 0.25), 0)
        z = dict(kind="zone", side="high", bottom=105, top=107)
        self.assertIsNone(DL._reach(z, [self.C(0, 105, 100)], 0, 10, 0.25))       # touch of the near edge
        self.assertEqual(DL._reach(z, [self.C(0, 105.25, 100)], 0, 10, 0.25), 0)

    def test_pairing_table(self):
        self.assertEqual(DL.EXECUTION_FOR_DRAW, {"M": "D", "W": "4h", "D": "1h", "4h": "15m", "1h": "5m", "15m": "1m"})


class EndToEnd(unittest.TestCase):
    def setUp(self):
        rows = [(100, 110, 90, 100)] * 30 + [(100, 104, 96, 100), (100, 102, 85, 90)]
        self.d = D(rows)
        self.w = [dict(time=day(0) - 7 * 86400, open=100, high=200, low=95, close=100), dict(time=day(0), open=100, high=110, low=90, close=100)]
        # chart: 1h candles for the last day (index 31) plus the day after (32)
        self.d.append(dict(time=day(32), open=90, high=91, low=80, close=82))
        cs = []
        for i in range(48):
            t = day(31) + i * 3600
            p = 100 - i * 0.5 if i < 24 else 88 - (i - 24) * 0.5
            cs.append((t, p, p + 0.5, p - 0.75, p - 0.25))
        self.cs = cs

    def test_output_shape_no_bias(self):
        o = DL.draw_on_liquidity(self.cs, "1h", self.d, self.w, [], tick=0.25)[0]
        for k in ("terminal_above", "terminal_below", "intermediates", "adr", "reference_price", "computed_at"):
            self.assertIn(k, o)
        self.assertFalse([k for k in o if "bias" in k or k in ("tiebreak", "recommendation", "dealing_range")])
        self.assertEqual(o["adr_days_used"], 30)
        self.assertTrue(all(c["distance"] <= o["adr"] for c in o["intermediates"]))
        self.assertFalse(any("with_bias" in c for c in o["intermediates"]))

    def test_time_cycle_levels_are_draw_candidates(self):
        o = DL.draw_on_liquidity(self.cs, "1h", self.d, self.w, [], tick=0.25)[0]
        cyc = [c for c in o["intermediates"] if c.get("source") == "cycle"]
        self.assertTrue(cyc)
        self.assertTrue(all(c["kind"] == "level" for c in cyc))
        self.assertTrue(all(c["type"].startswith(("90m ", "4h ", "6h ")) for c in cyc))
        self.assertTrue(all(c["distance"] <= o["adr"] for c in cyc))
        for c in cyc:
            t = o["terminal_above"] if c["side"] == "high" else o["terminal_below"]
            if t:
                n = DL._near(c)
                self.assertTrue(n < t["price"] if c["side"] == "high" else n > t["price"])

    def test_both_terminals_nearer_likely_first(self):
        w = [dict(time=day(0) - 7 * 86400, open=100, high=200, low=50, close=100), self.w[1]]
        o = DL.draw_on_liquidity(self.cs, "1h", self.d, w, [], tick=0.25)[0]
        self.assertEqual((o["terminal_below"]["price"], o["terminal_below"]["likely_first"]), (85, True))   # PDL 3.25 away beats PDH 102
        up, dn = o["terminal_above"], o["terminal_below"]
        self.assertIsNotNone(up)
        self.assertIn(up["timeframe"], ("D", "W", "M"))
        self.assertIn(dn["timeframe"], ("D", "W", "M"))
        self.assertEqual(dn["distance"], o["reference_price"] - dn["price"])
        self.assertEqual(up["distance"], up["price"] - o["reference_price"])
        self.assertEqual(dn["likely_first"], dn["distance"] < up["distance"])
        self.assertNotEqual(up["likely_first"], dn["likely_first"])

    def test_intermediates_inside_terminals(self):
        o = DL.draw_on_liquidity(self.cs, "1h", self.d, self.w, [], tick=0.25)[0]
        for c in o["intermediates"]:
            t = o["terminal_above"] if c["side"] == "high" else o["terminal_below"]
            if t:
                n = DL._near(c)
                self.assertTrue(n < t["price"] if c["side"] == "high" else n > t["price"])
            self.assertIn("reached_time", c)

    def test_terminal_pdl_and_weekly(self):
        o = DL.draw_on_liquidity(self.cs, "1h", self.d, self.w, [], tick=0.25)[0]
        up, dn = o["terminal_above"], o["terminal_below"]
        self.assertEqual((up["type"], up["price"], up["reached"]), ("previous day high", 102, False))
        self.assertEqual((dn["type"], dn["price"], dn["reached"]), ("previous day low", 85, True))
        self.assertIsNotNone(dn["reached_time"])
        self.assertNotIn(85, [c["price"] for c in o["intermediates"] if c["kind"] == "level" and c["side"] == "low"])

    def test_daily_swing_never_terminal(self):
        o = DL.draw_on_liquidity(self.cs, "1h", self.d, self.w, [], tick=0.25)[0]
        self.assertFalse(any(t["type"].startswith("daily swing") for t in (o["terminal_above"], o["terminal_below"]) if t))

    def test_single_terminal_is_likely_first(self):
        # chart shifted +500: the reference price is above every terminal candidate, so only "below" exists
        cs = [(t, p + 500, h + 500, l + 500, c + 500) for (t, p, h, l, c) in self.cs]
        o2 = DL.draw_on_liquidity(cs, "1h", self.d, self.w, [], tick=0.25)[0]
        self.assertIsNone(o2["terminal_above"])
        self.assertTrue(o2["terminal_below"]["likely_first"])

    def test_open_side_from_open_vs_current_price(self):
        o = DL.draw_on_liquidity(self.cs, "1h", self.d, self.w, [], tick=0.25)[0]
        for c in o["intermediates"]:
            if c["kind"] == "open":
                self.assertEqual(c["side"], "high" if c["price"] > o["reference_price"] else "low")
                self.assertEqual(c["distance"], abs(c["price"] - o["reference_price"]))

    def test_midnight_open_swept_only_in_rth(self):
        t0 = day(31)                                   # 18:00 ET open of the day
        cs = [(t0 - 3600, 100, 100.25, 99.75, 100)]    # reference price 100
        for i in range(23):
            t = t0 + i * 3600
            hr = dt.datetime.fromtimestamp(t, ET).hour
            if hr == 0:
                cs.append((t, 103, 103, 102.5, 102.75))      # midnight candle: open 103 (above price)
            elif hr in (1, 16):
                cs.append((t, 102, 103.25, 101.5, 102))      # ETH touches 01:00 and 16:00 ET: do not count
            elif hr == 10:
                cs.append((t, 102, 103, 101.5, 102))         # RTH touch at 10:00 ET: counts
            else:
                cs.append((t, 101, 101.5, 100.5, 101))
        o = DL.draw_on_liquidity(cs, "1h", self.d[:33], self.w, [], tick=0.25)
        o = [x for x in o if x["start"] == t0][0]
        mo = [c for c in o["intermediates"] if c["type"] == "midnight open"]
        self.assertEqual(len(mo), 1)
        self.assertEqual((mo[0]["price"], mo[0]["side"]), (103, "high"))
        self.assertEqual(dt.datetime.fromtimestamp(mo[0]["reached_time"], ET).hour, 10)
        cs_no_rth = [c if dt.datetime.fromtimestamp(c[0], ET).hour != 10 else (c[0], 101, 101.5, 100.5, 101) for c in cs]
        o2 = [x for x in DL.draw_on_liquidity(cs_no_rth, "1h", self.d[:33], self.w, [], tick=0.25) if x["start"] == t0][0]
        mo2 = [c for c in o2["intermediates"] if c["type"] == "midnight open"]
        self.assertEqual((len(mo2), mo2[0]["reached"]), (1, False))

    def test_no_bias_functions(self):
        for f in ("daily_bias", "weekly_bias", "h4_bias", "combine_bias", "h4_candles"):
            self.assertFalse(hasattr(DL, f))

    def test_rejects_daily_chart(self):
        with self.assertRaises(ValueError):
            DL.draw_on_liquidity(self.cs, "D", self.d, self.w, [])


if __name__ == "__main__":
    unittest.main()
