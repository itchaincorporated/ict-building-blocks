import os, sys, unittest, datetime as dt
from ict_blocks import liquidity as Q
from ict_blocks.liquidity import liquidity, liquidity_at, resting_at, order_flow_timeframe, order_flow_timeframes
from ict_blocks.order_block_2016 import ET


def ts(h, m=0, day=19):
    return int(dt.datetime(2026, 10, day, h, m, tzinfo=ET).timestamp())


def bars15(rows, start):
    """15m candles (time, open, high, low, close) from rows of (high, low[, close])."""
    out = []
    for i, r in enumerate(rows):
        h, l = r[0], r[1]
        c = r[2] if len(r) > 2 else l + 1
        out.append((start + i * 900, l + 1, h, l, c))
    return out


def D(n, spec=None, last_end=None, rng=100):
    """n completed daily candles, `rng` range, highs 2000, 2050, ... unless spec {index: high} overrides."""
    last_end = last_end if last_end is not None else ts(8, 30) - 3600
    out = []
    for i in range(n):
        end = last_end - (n - 1 - i) * 86400
        h = (spec or {}).get(i, 2000 + i * 50)
        out.append(dict(time=end - 86400, high=h, low=h - rng, end=end))
    return out


QUIET = [(60, 50)] * 12                       # chart prices far below every level used here


def run(rows, htf=None, start=None, of="4h", **kw):
    cs = bars15(rows, ts(8, 30) if start is None else start)
    return liquidity(cs, "15m", htf or {}, of, tick=0.25, **kw), cs


def by(levels, source=None, group=None, side=None, price=None):
    return [l for l in levels if (source is None or l["source"] == source) and (group is None or l["group"] == group)
            and (side is None or l["side"] == side) and (price is None or l["price"] == price)]


def flat4h(n, spec=None, end=None):
    """n flat 4h candles (range 10), highs overridden by spec {index: high}, ending at `end`."""
    end = end if end is not None else ts(8, 30) - 3600
    out = []
    for i in range(n):
        t = end - (n - i) * 14400
        h = (spec or {}).get(i, 100)
        out.append((t, h - 5, h, h - 10, h - 3))
    return out


class Helper(unittest.TestCase):
    def test_order_flow_pairing_table(self):
        self.assertEqual(order_flow_timeframe("5m"), "4h")
        self.assertEqual(order_flow_timeframe("15m"), "D")
        self.assertEqual(order_flow_timeframe("1h"), "W")
        self.assertEqual(order_flow_timeframe("4h"), "M")
        self.assertEqual(order_flow_timeframe("15s"), "15m")
        self.assertEqual(order_flow_timeframes("1m"), ["4h", "1h"])
        with self.assertRaises(ValueError):
            order_flow_timeframe("1m")                      # the table lists 1m under two rows: the caller chooses


class Sources(unittest.TestCase):
    def fixture(self):
        d = D(35, {30: 1000, 33: 995})                       # two daily highs 5 apart: a daily equal-highs cluster
        w = [dict(time=ts(8) - (14 - i) * 7 * 86400, high=5000 + i * 300, low=4000 + i * 300) for i in range(14)]
        m = [dict(time=ts(8) - (5 - i) * 30 * 86400, high=9000 + i * 300, low=8000 + i * 300) for i in range(5)]
        for x in w:
            x["end"] = x["time"] + 7 * 86400
        for x in m:
            x["end"] = x["time"] + 30 * 86400
        # 4h order-flow series: 40 flat candles with swing highs 105 and 104 (an equal-highs cluster on the 4h group)
        series = {"4h": flat4h(46, {40: 105, 43: 104})}
        rows = [(60, 50)] * 12
        cs = bars15(rows, ts(9, 30))                           # 09:30-12:15: covers the NY AM session window 09:30-12:00
        return liquidity(cs, "15m", {"D": d, "W": w, "M": m}, "4h", tick=0.25, series=series), cs, d, w, m

    def test_five_sources_are_present(self):
        lv, cs, d, w, m = self.fixture()
        self.assertEqual({l["source"] for l in lv}, {"htf", "swing", "session", "cycle", "equal"})
        self.assertEqual({l["group"] for l in by(lv, "htf")}, {"M", "W", "D"})
        self.assertEqual({l["label"] for l in by(lv, "session")}, {"NY AM"})
        self.assertEqual({l["label"] for l in by(lv, "cycle")}, {"90m 10:00"})
        self.assertTrue(by(lv, "swing", "4h", "high"))
        eq = by(lv, "equal")
        self.assertEqual({(l["group"], l["label"], l["bias"]) for l in eq if l["side"] == "high"},
                         {("D", "equal highs", "buy-side"), ("4h", "equal highs", "buy-side")})

    def test_level_fields_and_sides(self):
        lv, cs, d, w, m = self.fixture()
        hi = by(lv, "htf", "D", "high", 1000)[0]
        self.assertEqual((hi["bias"], hi["state"], hi["exists_from"], hi["time"], hi["swept_time"], hi["sweeps"]),
                         ("buy-side", "resting", d[30]["end"], d[30]["time"], None, []))
        lo = by(lv, "htf", "D", "low", 900)[0]
        self.assertEqual(lo["bias"], "sell-side")

    def test_higher_timeframe_candles_last_3_12_20_completed(self):
        lv, cs, d, w, m = self.fixture()
        for g, lst, n in (("D", d, 20), ("W", w, 12), ("M", m, 3)):
            lvl = [l for l in by(lv, "htf", g, "high")]
            # candle i is live until candle i+n completes (its end)
            if 1 + n < len(lst):                      # aged out unswept: not tracked, not returned
                self.assertEqual([l for l in lvl if l["time"] == lst[1]["time"] and l["state"] == "resting"], [], g)
            last = [l for l in lvl if l["time"] == lst[-1]["time"]][0]
            self.assertIsNone(last["expires"])
            self.assertTrue(all(l["expires"] is None for l in lvl if l["state"] == "resting"), g)
        at = liquidity_at(lv, cs[0][0])
        live = {g: sorted(l["time"] for l in at if l["source"] == "htf" and l["group"] == g and l["side"] == "high") for g in "DWM"}
        self.assertEqual(len(live["D"]), 20)
        self.assertEqual(live["D"][0], d[-20]["time"])
        self.assertEqual(len(live["W"]), 12)
        self.assertEqual(len(live["M"]), 3)

    def test_forming_candle_is_not_a_level(self):
        d = D(5)
        d.append(dict(time=d[-1]["end"], high=7000, low=6900))               # no end: still forming
        lv, _ = run(QUIET, {"D": d})
        self.assertEqual(by(lv, "htf", "D", price=7000), [])
        self.assertEqual(len(by(lv, "htf", "D", "high")), 5)

    def test_prior_day_and_prior_week_labels(self):
        lv, cs, d, w, m = self.fixture()
        at = liquidity_at(lv, cs[0][0])
        day = [l for l in at if l["prior"] == "prior day"]
        week = [l for l in at if l["prior"] == "prior week"]
        self.assertEqual(sorted((l["side"], l["time"]) for l in day), sorted([("high", d[-1]["time"]), ("low", d[-1]["time"])]))
        self.assertEqual({l["time"] for l in week}, {w[-1]["time"]})
        self.assertTrue(all(l["group"] == "D" for l in day))

    def test_session_levels_exist_once_the_window_has_ended(self):
        rows = [(70, 50), (80, 55), (75, 52), (72, 51)] + [(60, 50)] * 6          # 09:30..11:45 -> high 80, low 50
        cs = bars15(rows, ts(9, 30))
        lv = liquidity(cs, "15m", {}, "4h", tick=0.25)
        s = {(l["label"], l["side"]): l for l in by(lv, "session")}
        self.assertEqual(set(s), {("NY AM", "high"), ("NY AM", "low")})
        self.assertEqual((s[("NY AM", "high")]["price"], s[("NY AM", "high")]["exists_from"], s[("NY AM", "high")]["time"]),
                         (80, ts(12, 0), ts(9, 45)))
        self.assertEqual(s[("NY AM", "low")]["price"], 50)
        short = liquidity(cs[:-1], "15m", {}, "4h", tick=0.25)                       # data ends 11:45: window not over yet
        self.assertEqual(by(short, "session"), [])

    def test_order_flow_swings_come_from_the_order_flow_timeframe(self):
        series = {"4h": flat4h(10, {5: 105}), "1h": [(ts(0) + i * 3600, 90, 120 if i == 3 else 100, 90, 95) for i in range(10)]}
        cs = bars15(QUIET, ts(8, 30))
        four = liquidity(cs, "15m", {}, "4h", tick=0.25, series=series)
        one = liquidity(cs, "15m", {}, "1h", tick=0.25, series=series)
        self.assertEqual([l["price"] for l in by(four, "swing", side="high")], [105])
        self.assertEqual([l["price"] for l in by(one, "swing", side="high")], [120])
        sw = by(four, "swing", side="high")[0]
        ser = series["4h"]
        self.assertEqual((sw["group"], sw["time"], sw["exists_from"]), ("4h", ser[5][0], ser[6][0] + 14400))   # confirmed when candle 6 completes

    def test_order_flow_swings_expire_after_120_candles(self):
        series = {"4h": flat4h(140, {5: 105}, end=ts(8, 30) - 3600)}
        cs = bars15(QUIET, ts(8, 30))
        lv = liquidity(cs, "15m", {}, "4h", tick=0.25, series=series)
        self.assertEqual(by(lv, "swing", side="high"), [])                              # expired unswept: not tracked, not returned
        self.assertEqual(by(liquidity_at(lv, cs[0][0]), "swing", side="high"), [])      # nor in the as-of list
        self.assertEqual(by(resting_at(lv, cs[0][0]), "swing", side="high"), [])
        self.assertNotIn("expired", {l["state"] for l in lv})
        short = {"4h": flat4h(120, {5: 105}, end=ts(8, 30) - 3600)}                     # expiry candle 125 is not in the data
        lv = liquidity(cs, "15m", {}, "4h", tick=0.25, series=short)
        sw = by(lv, "swing", side="high")[0]
        self.assertEqual((sw["expires"], sw["state"]), (None, "resting"))


class ExpiredLevelsAreNotTracked(unittest.TestCase):
    """Trader's choice: only two states exist, resting and swept. A level that expires unswept is not tracked."""

    LONG = [(60, 50)] * 20                                                # the data runs past the expiry candle's end

    def swing_run(self, rows, offset):
        series = {"4h": flat4h(140, {5: 105}, end=ts(8, 30) - 3600)}
        exp = series["4h"][125][0]                                      # the 4h swing high at index 5 expires here
        cs = bars15(rows, exp + offset)
        return liquidity(cs, "15m", {}, "4h", tick=0.25, series=series), cs, exp

    def test_swept_before_expiry_stays_swept_in_the_full_output(self):
        lv, cs, exp = self.swing_run([(106, 50)] + self.LONG, -1800)         # trades above 105 half an hour before the expiry
        sw = by(lv, "swing", side="high")
        self.assertEqual([(l["state"], l["swept_time"], l["expires"]) for l in sw], [("swept", cs[0][0], exp)])

    def test_swept_after_expiry_is_dropped(self):
        lv, cs, exp = self.swing_run(QUIET + [(106, 50)] + self.LONG, -900)  # the level expired first; the later trade is no sweep
        self.assertEqual(by(lv, "swing", side="high"), [])

    def test_unswept_expired_level_is_dropped_everywhere(self):
        lv, cs, exp = self.swing_run(self.LONG, -900)
        self.assertEqual(by(lv, "swing", side="high"), [])
        for t in (cs[0][0], cs[-1][0]):
            self.assertEqual(by(liquidity_at(lv, t), "swing", side="high"), [])
            self.assertEqual(by(resting_at(lv, t), "swing", side="high"), [])

    def test_no_expired_state_anywhere_in_any_source(self):
        series = {"4h": flat4h(200, {5: 105, 40: 105, 43: 104})}
        lv, cs = run(QUIET, {"D": D(40, {5: 3000, 8: 2995})}, series=series)
        self.assertTrue(lv)
        self.assertEqual({l["state"] for l in lv} - {"resting", "swept"}, set())
        for l in by(lv, "equal"):
            self.assertEqual({m["state"] for m in l["members"]} - {"resting", "swept"}, set())
        self.assertEqual({l["state"] for l in liquidity_at(lv, cs[-1][0])} - {"resting", "swept"}, set())


class SweepRules(unittest.TestCase):
    htf = {"D": D(5, {4: 100})}                              # daily high 100 exists from 07:30

    def level(self, rows, **kw):
        lv, cs = run(rows, self.htf, **kw)
        return by(lv, "htf", "D", "high", 100)[0], cs

    def test_touch_is_not_a_sweep_one_tick_is(self):
        l, _ = self.level([(100, 90)] + QUIET)
        self.assertEqual((l["state"], l["swept_time"]), ("resting", None))
        l, cs = self.level([(100.25, 90)] + QUIET)
        self.assertEqual((l["state"], l["swept_time"]), ("swept", cs[0][0]))

    def test_close_beyond_on_the_level_or_back_inside_sweep_identically(self):
        out = []
        for close in (100.5, 100, 95):
            lv, cs = run([(101, 94, close)] + QUIET, self.htf)
            out.append([(l["price"], l["state"], l["swept_time"], l["sweeps"]) for l in lv])
        self.assertEqual(out[0], out[1])
        self.assertEqual(out[1], out[2])
        self.assertIn((100, "swept", ts(8, 30), [dict(time=ts(8, 30), session="ETH")]), out[0])

    def test_only_time_high_and_low_are_read(self):
        cs = bars15([(101, 94, 100.5)] + QUIET, ts(8, 30))
        scrambled = [(t, -1, h, l, 9999) for (t, o, h, l, c) in cs]
        self.assertEqual(liquidity(cs, "15m", self.htf, "4h", tick=0.25), liquidity(scrambled, "15m", self.htf, "4h", tick=0.25))

    def test_first_sweep_in_eth_consumes_the_level_for_rth_too(self):
        rows = [(60, 50)] * 3 + [(101, 94)] + [(60, 50)] * 4 + [(102, 94)] + [(60, 50)] * 3     # 09:15 ETH sweep, then 10:30 RTH sweep
        start = ts(8, 30)
        lv, cs = run(rows, self.htf, start=start)
        l = by(lv, "htf", "D", "high", 100)[0]
        self.assertEqual(l["swept_time"], ts(9, 15))
        self.assertEqual([(s["time"], s["session"]) for s in l["sweeps"]], [(ts(9, 15), "ETH")])

    def test_first_sweep_in_rth_is_marked_rth(self):
        rows = [(60, 50)] * 4 + [(101, 94)] + [(60, 50)] * 3                                        # 09:30 candle
        lv, cs = run(rows, self.htf)
        l = by(lv, "htf", "D", "high", 100)[0]
        self.assertEqual([(s["time"], s["session"]) for s in l["sweeps"]], [(ts(9, 30), "RTH")])

    def test_a_trade_before_the_level_exists_is_not_a_sweep(self):
        lv, cs = run(QUIET, {"D": D(5, {4: 100}, last_end=ts(9, 0))})            # the daily candle ends 09:00
        l = by(lv, "htf", "D", "high", 100)[0]
        self.assertEqual(l["exists_from"], ts(9, 0))
        rows = [(101, 94)] * 1 + [(60, 50)] * 5                                   # 08:30 candle trades above 100, before 09:00
        lv, cs = run(rows, {"D": D(5, {4: 100}, last_end=ts(9, 0))})
        l = by(lv, "htf", "D", "high", 100)[0]
        self.assertEqual((l["state"], l["swept_time"]), ("resting", None))
        rows = [(60, 50)] * 2 + [(101, 94)] + [(60, 50)] * 3                      # 09:00 candle: after it became a level
        lv, cs = run(rows, {"D": D(5, {4: 100}, last_end=ts(9, 0))})
        self.assertEqual(by(lv, "htf", "D", "high", 100)[0]["swept_time"], ts(9, 0))

    def test_swept_level_is_kept_with_its_state_and_only_unswept_is_liquidity(self):
        lv, cs = run([(101, 94)] + QUIET, self.htf)
        at = liquidity_at(lv, cs[-1][0])
        s = [l for l in at if l["price"] == 100 and l["source"] == "htf" and l["side"] == "high"][0]
        self.assertEqual(s["state"], "swept")
        self.assertNotIn(100, [l["price"] for l in resting_at(lv, cs[-1][0]) if l["source"] == "htf" and l["side"] == "high"])
        self.assertIn(100, [l["price"] for l in resting_at(lv, cs[0][0]) if l["source"] == "htf" and l["side"] == "high"])   # at the sweeping candle's open it still rested

    def test_filtering_applies_to_every_source(self):
        d = D(35, {30: 1000, 33: 995})
        series = {"4h": flat4h(46, {40: 105, 43: 104})}
        rows = [(60, 50)] * 3 + [(106, 50)] + [(60, 50)] * 8                       # sweeps 4h 105/104, nothing of daily
        cs = bars15(rows, ts(8, 30))
        lv = liquidity(cs, "15m", {"D": d}, "4h", tick=0.25, series=series)
        end = cs[-1][0] + 900
        rest = resting_at(lv, end)
        self.assertEqual([l for l in rest if l["source"] in ("swing", "equal") and l["group"] == "4h"], [])
        self.assertTrue([l for l in lv if l["source"] == "swing" and l["state"] == "swept"])
        self.assertTrue([l for l in rest if l["source"] == "equal" and l["group"] == "D"])


class Clusters(unittest.TestCase):
    def setUp(self):
        self.d = D(35, {30: 1000, 33: 995})

    def test_cluster_is_its_own_level_and_members_stay_levels(self):
        lv, cs = run(QUIET, {"D": self.d})
        c = by(lv, "equal", "D", "high")[0]
        self.assertEqual((c["price"], c["label"], c["bias"], c["exists_from"], c["expires"]), (1000, "equal highs", "buy-side", self.d[33]["end"], None))
        self.assertEqual([m["price"] for m in c["members"]], [1000, 995])
        self.assertEqual(sorted(l["price"] for l in by(lv, "htf", "D", "high") if l["price"] in (1000, 995)), [995, 1000])   # members are levels too

    def test_cluster_state_is_independent_of_its_members(self):
        rows = [(60, 50)] * 3 + [(997, 50)] + [(60, 50)] * 8                       # trades above 995 (member) but not above 1000 (cluster)
        lv, cs = run(rows, {"D": self.d})
        c = by(lv, "equal", "D", "high")[0]
        self.assertEqual(c["state"], "resting")
        self.assertEqual([(m["price"], m["state"]) for m in c["members"]], [(1000, "resting"), (995, "swept")])
        self.assertEqual(by(lv, "htf", "D", "high", 995)[0]["state"], "swept")
        self.assertEqual(by(lv, "htf", "D", "high", 1000)[0]["state"], "resting")
        rows = [(60, 50)] * 3 + [(997, 50)] + [(60, 50)] * 3 + [(1000.25, 50)] + [(60, 50)] * 4   # later it trades above 1000 too
        lv, cs = run(rows, {"D": self.d})
        c = by(lv, "equal", "D", "high")[0]
        self.assertEqual((c["state"], c["swept_time"]), ("swept", ts(8, 30) + 7 * 900))
        self.assertEqual(by(lv, "htf", "D", "high", 995)[0]["swept_time"], ts(8, 30) + 3 * 900)

    def test_cluster_close_variants_sweep_identically(self):
        out = []
        for close in (1001, 1000, 990):
            lv, _ = run(QUIET[:1] + [(1001, 950, close)] + QUIET, {"D": self.d})     # second bar: the first one is not a sweep
            out.append([(l["source"], l["price"], l["state"], l["swept_time"], l["sweeps"]) for l in lv])
        self.assertEqual(out[0], out[1])
        self.assertEqual(out[1], out[2])
        self.assertIn(("equal", 1000, "swept", ts(8, 30) + 900, [dict(time=ts(8, 30) + 900, session="ETH")]), out[0])

    def test_cluster_swept_by_the_very_first_bar_is_not_listed(self):
        # Trader's choice: never rests as liquidity, so it is not reported (the members stay levels of their own source)
        lv, cs = run([(1001, 950)] + QUIET, {"D": self.d})
        self.assertEqual(by(lv, "equal", "D", "high"), [])
        self.assertEqual(by(liquidity_at(lv, cs[-1][0]), "equal", "D", "high"), [])
        self.assertEqual(by(lv, "htf", "D", "high", 1000)[0]["state"], "swept")            # members' own state unchanged
        self.assertEqual(by(lv, "htf", "D", "high", 995)[0]["state"], "swept")
        lv, cs = run(QUIET[:1] + [(1001, 950)] + QUIET, {"D": self.d})                      # swept on the second bar: kept
        c = by(lv, "equal", "D", "high")
        self.assertEqual([(x["price"], x["state"], x["swept_time"]) for x in c], [(1000, "swept", ts(8, 30) + 900)])

    def test_cluster_follows_its_own_expiry(self):
        series = {"4h": flat4h(200, {40: 105, 43: 104})}
        lv, cs = run(QUIET, {}, series=series)
        self.assertEqual(by(lv, "equal", "4h", "high"), [])                       # expired unswept (index 40 + 120): not tracked
        self.assertEqual(by(liquidity_at(lv, cs[0][0]), "equal", "4h"), [])
        self.assertNotIn("expired", {l["state"] for l in lv})
        series = {"4h": flat4h(160, {40: 105, 43: 104})}                          # the expiry candle (160) is not in the data yet
        lv, cs = run(QUIET, {}, series=series)
        c = by(lv, "equal", "4h", "high")[0]
        self.assertEqual((c["expires"], c["state"]), (None, "resting"))

    def test_cluster_exists_from_when_it_completes(self):
        series = {"4h": flat4h(50, {40: 105, 43: 104})}
        lv, cs = run(QUIET, {}, series=series)
        c = by(lv, "equal", "4h", "high")[0]
        self.assertEqual(c["exists_from"], series["4h"][44][0] + 14400)            # swing at 43 is confirmed by candle 44, completes at its end
        self.assertEqual(by(liquidity_at(lv, c["exists_from"] - 1), "equal", "4h"), [])
        self.assertEqual(len(by(liquidity_at(lv, c["exists_from"]), "equal", "4h", "high")), 1)



def bars1(rows, start):
    """1m candles (time, open, high, low, close) from rows of (high, low)."""
    return [(start + i * 60, l + 1, h, l, l + 1) for i, (h, l) in enumerate(rows)]


class OneMinuteExecution(unittest.TestCase):
    """Trader's choice: for a 1m execution timeframe both order-flow options (4h and 1h) are drawn, each level tagged."""

    def series(self):
        return {"4h": flat4h(10, {5: 105}),
                "1h": [(ts(0) + i * 3600, 90, 120 if i == 3 else 100, 90, 95) for i in range(8)]}

    def test_order_flow_timeframes_for_1m_returns_both(self):
        self.assertEqual(order_flow_timeframes("1m"), ["4h", "1h"])

    def test_1m_liquidity_has_the_levels_of_both_order_flow_timeframes_tagged(self):
        cs = bars1([(60, 50)] * 12, ts(8, 30))
        d = D(5)
        lv = liquidity(cs, "1m", {"D": d}, None, tick=0.25, series=self.series())      # nothing named: both
        sw = by(lv, "swing", side="high")
        self.assertEqual(sorted((l["orderflow_tf"], l["group"], l["price"]) for l in sw), [("1h", "1h", 120), ("4h", "4h", 105)])
        self.assertEqual({l["orderflow_tf"] for l in lv if l["source"] != "swing"}, {None})
        self.assertTrue(by(lv, "htf"))
        self.assertEqual(lv, liquidity(cs, "1m", {"D": d}, tick=0.25, series=self.series()))   # the argument may be left out
        self.assertEqual(lv, liquidity(cs, "1m", {"D": d}, ["4h", "1h"], tick=0.25, series=self.series()))

    def test_1m_both_timeframes_contain_what_each_one_alone_gives(self):
        cs = bars1([(60, 50)] * 12, ts(8, 30))
        both = liquidity(cs, "1m", {}, None, tick=0.25, series=self.series())
        four = liquidity(cs, "1m", {}, "4h", tick=0.25, series=self.series())
        one = liquidity(cs, "1m", {}, "1h", tick=0.25, series=self.series())
        key = lambda l: (l["source"], l["group"], l["side"], l["price"], l["exists_from"], l["orderflow_tf"])
        self.assertEqual(sorted(map(key, by(both, "swing"))), sorted(list(map(key, by(four, "swing"))) + list(map(key, by(one, "swing")))))
        self.assertEqual({l["orderflow_tf"] for l in by(four, "swing")}, {"4h"})
        self.assertEqual({l["orderflow_tf"] for l in by(one, "swing")}, {"1h"})

    def test_single_order_flow_timeframe_execution_is_tagged_with_it(self):
        cs = bars15(QUIET, ts(8, 30))
        lv = liquidity(cs, "15m", {}, "4h", tick=0.25, series={"4h": flat4h(10, {5: 105})})
        self.assertEqual({l["orderflow_tf"] for l in by(lv, "swing")}, {"4h"})
        lv = liquidity(cs, "15m", {}, None, tick=0.25, series={"4h": flat4h(10, {5: 105})})   # the table gives 15m the daily candles
        self.assertEqual(by(lv, "swing"), [])

    def test_known_limitation_daily_weekly_monthly_execution_raises(self):
        for tf in ("D", "W", "M"):
            with self.assertRaises(ValueError):
                liquidity(bars15(QUIET, ts(8, 30)), tf, {}, "4h", tick=0.25)


class SessionTag(unittest.TestCase):
    """Trader's choice: session levels are tagged "<Session> <High|Low> <Mon>-<DD>"; candle, swing, cluster: None."""

    def levels(self):
        start = ts(18, 0, day=20)                                # Oct 20 18:00 ET -> Oct 21 17:00 ET, continuous 15m
        rows = [(60 + (i % 7), 50 - (i % 5)) for i in range(int((ts(17, 0, day=21) - start) / 900))]
        return liquidity(bars15(rows, start), "15m", {"D": D(25)}, "4h", tick=0.25)

    def test_each_session_high_and_low_is_tagged(self):
        tags = {(l["label"], l["side"]): l["tag"] for l in by(self.levels(), "session")}
        self.assertEqual(tags, {("Asia", "high"): "Asia High Oct-20", ("Asia", "low"): "Asia Low Oct-20",
                                ("London", "high"): "London High Oct-21", ("London", "low"): "London Low Oct-21",
                                ("NY Pre", "high"): "NY Pre High Oct-21", ("NY Pre", "low"): "NY Pre Low Oct-21",
                                ("NY AM", "high"): "NY AM High Oct-21", ("NY AM", "low"): "NY AM Low Oct-21",
                                ("NY Lunch", "high"): "NY Lunch High Oct-21", ("NY Lunch", "low"): "NY Lunch Low Oct-21",
                                ("NY PM", "high"): "NY PM High Oct-21", ("NY PM", "low"): "NY PM Low Oct-21"})

    def test_asia_tag_date_is_the_evening_its_1800_open_falls_on(self):
        start = ts(18, 0, day=19)                                # Asia 18:00 Oct 19 -> 02:00 Oct 20: tagged Oct-19
        rows = [(60 + (i % 7), 50 - (i % 5)) for i in range(int((ts(2, 0, day=20) - start) / 900))]
        lv = liquidity(bars15(rows, start), "15m", {}, "4h", tick=0.25)
        self.assertEqual({l["tag"] for l in by(lv, "session")}, {"Asia High Oct-19", "Asia Low Oct-19"})

    def test_non_session_levels_have_no_tag(self):
        lv = self.levels()
        self.assertTrue(by(lv, "htf"))
        self.assertTrue(by(lv, "cycle"))
        self.assertEqual({l["tag"] for l in lv if l["source"] != "session"}, {None})

    def test_format_month_abbreviation_and_two_digit_day(self):
        E = Q.E
        self.assertEqual(E.session_tag("NY PM", "high", dt.date(2026, 1, 5)), "NY PM High Jan-05")
        self.assertEqual(E.session_tag("London", "low", dt.date(2026, 12, 31)), "London Low Dec-31")
        self.assertEqual([E.session_tag("Asia", "high", dt.date(2026, m, 1))[-6:-3] for m in range(1, 13)],
                         ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])


def narrowing(n):
    """n rows whose highs fall and lows rise by one tick each bar, so no later bar trades beyond an earlier one."""
    return [(1000 - 0.25 * i, 100 + 0.25 * i) for i in range(n)]


def nbars(start, end):
    """Number of 15m bars from start to end."""
    return int((end - start) / 900)


class SessionWindows(unittest.TestCase):
    """Trader's choice: six back-to-back session windows, start inclusive, end exclusive, ET (liquidity.md section 2)."""

    def test_six_windows_run_back_to_back(self):
        e = Q.E
        self.assertEqual(e.SESSIONS, {"Asia": (18, 0, 26, 0), "London": (2, 0, 8, 0), "NY Pre": (8, 0, 9, 30),
                                      "NY AM": (9, 30, 12, 0), "NY Lunch": (12, 0, 13, 30), "NY PM": (13, 30, 17, 0)})
        w = {k: (h1 * 60 + m1, h2 * 60 + m2) for k, (h1, m1, h2, m2) in e.SESSIONS.items()}
        order = ["London", "NY Pre", "NY AM", "NY Lunch", "NY PM"]
        for a, b in zip(order, order[1:]):
            self.assertEqual(w[a][1], w[b][0])                          # each ends where the next starts
        self.assertEqual(w["NY PM"][1], 17 * 60)                        # then the 17:00-18:00 maintenance break
        self.assertEqual(w["Asia"][0], 18 * 60)
        self.assertEqual(w["Asia"][1] % 1440, w["London"][0])           # Asia runs through midnight into London

    def test_start_minute_is_inside_and_end_minute_is_outside(self):
        start = ts(8, 0)                                                 # 08:00 .. 13:15, 22 bars
        rows = [(60, 50)] * nbars(start, ts(13, 30))
        rows[5] = (70, 50)                                               # 09:15, last NY Pre bar
        rows[6] = (80, 50)                                               # 09:30, first NY AM bar
        rows[16] = (90, 50)                                              # 12:00, first NY Lunch bar
        lv = liquidity(bars15(rows, start), "15m", {}, "4h", tick=0.25)
        s = {(l["label"], l["side"]): l for l in by(lv, "session")}
        self.assertEqual(sorted({k[0] for k in s}), ["NY AM", "NY Lunch", "NY Pre"])
        self.assertEqual((s[("NY Pre", "high")]["price"], s[("NY Pre", "high")]["time"]), (70, ts(9, 15)))
        self.assertEqual((s[("NY AM", "high")]["price"], s[("NY AM", "high")]["time"]), (80, ts(9, 30)))
        self.assertEqual((s[("NY Lunch", "high")]["price"], s[("NY Lunch", "high")]["time"]), (90, ts(12, 0)))
        self.assertEqual([s[(n, "high")]["exists_from"] for n in ("NY Pre", "NY AM", "NY Lunch")],
                         [ts(9, 30), ts(12, 0), ts(13, 30)])

    def test_asia_runs_through_midnight_to_0200(self):
        start = ts(18, 0, 19)                                            # 18:00 Oct 19 .. 01:45 Oct 20
        rows = [(60, 50)] * nbars(start, ts(2, 0, 20))
        rows[26] = (99, 50)                                              # 00:30 Oct 20: inside Asia
        lv = liquidity(bars15(rows, start), "15m", {}, "4h", tick=0.25)
        hi = [l for l in by(lv, "session", side="high")]
        self.assertEqual([(l["label"], l["price"], l["time"], l["exists_from"]) for l in hi],
                         [("Asia", 99, ts(0, 30, 20), ts(2, 0, 20))])
        short = liquidity(bars15(rows[:-1], start), "15m", {}, "4h", tick=0.25)    # ends 01:45: not over yet
        self.assertEqual(by(short, "session"), [])

    def test_session_with_an_empty_first_minute_is_still_a_level(self):
        # data starts 09:00, before NY AM 09:30; no trade at 09:30; first bar in the window is 09:31
        times = [t for t in range(ts(9, 0), ts(12, 0), 60) if t != ts(9, 30)]
        cs = [(t, 51, 80 if t == ts(10, 0) else 60, 50, 52) for t in times]
        lv = liquidity(cs, "1m", {}, "4h", tick=0.25)
        s = {(l["label"], l["side"]): l for l in by(lv, "session") if l["label"] == "NY AM"}
        self.assertEqual(set(s), {("NY AM", "high"), ("NY AM", "low")})
        self.assertEqual((s[("NY AM", "high")]["price"], s[("NY AM", "low")]["price"],
                          s[("NY AM", "high")]["exists_from"]), (80, 50, ts(12, 0)))

    def test_maintenance_break_is_in_no_session(self):
        start = ts(13, 30)                                               # 13:30 .. 17:45
        rows = [(60, 50)] * nbars(start, ts(18, 0))
        rows[15] = (120, 50)                                             # 17:15: in the break, in no session
        lv = liquidity(bars15(rows, start), "15m", {}, "4h", tick=0.25)
        pm = [l for l in by(lv, "session") if l["label"] == "NY PM"]
        self.assertEqual(sorted((l["side"], l["price"]) for l in pm), [("high", 60), ("low", 50)])


class TimeCycles(unittest.TestCase):
    """Trader's choice: 90m, 4h and 6h cycle levels, with the boundaries of smt_cycle (liquidity.md section 2)."""

    def run_chart(self, start, end, rows=None):
        rows = rows if rows is not None else narrowing(nbars(start, end))
        return liquidity(bars15(rows, start), "15m", {}, "4h", tick=0.25)

    def labels(self, lv, group):
        return sorted(l["label"] for l in by(lv, "cycle", group, "high"))

    def test_90m_cycles_start_at_0100_and_exist_once_ended(self):
        start = ts(1, 0)                                                 # 01:00 .. 05:15
        lv = self.run_chart(start, ts(5, 30))
        self.assertEqual(self.labels(lv, "90m"), ["90m 01:00", "90m 02:30", "90m 04:00"])
        hi = by(lv, "cycle", "90m", "high", 1000)[0]
        self.assertEqual((hi["label"], hi["source"], hi["bias"], hi["state"], hi["time"], hi["exists_from"], hi["tag"],
                          hi["orderflow_tf"]), ("90m 01:00", "cycle", "buy-side", "resting", ts(1, 0), ts(2, 30), None, None))
        self.assertEqual(by(lv, "cycle", "90m", "low", 100)[0]["bias"], "sell-side")
        short = self.run_chart(start, ts(5, 15))                         # data ends 05:15: the 04:00 cycle is not over
        self.assertEqual(self.labels(short, "90m"), ["90m 01:00", "90m 02:30"])
        self.assertEqual(by(self.run_chart(start, ts(2, 15)), "cycle"), [])    # 01:00-02:15: nothing has ended

    def test_90m_cycle_2330_runs_to_0100(self):
        start = ts(22, 0, 19)                                            # 22:00 Oct 19 .. 01:45 Oct 20
        rows = narrowing(nbars(start, ts(2, 0, 20)))
        rows[10] = (1100, 100 + 0.25 * 10)                               # 00:30: inside the 23:30 cycle
        rows[11] = (1000 - 0.25 * 11, 50)                                # 00:45: inside it too
        lv = self.run_chart(start, ts(2, 0, 20), rows)
        c = {l["side"]: l for l in by(lv, "cycle", "90m") if l["label"] == "90m 23:30"}
        self.assertEqual((c["high"]["price"], c["low"]["price"]), (1100, 50))
        self.assertEqual((c["high"]["time"], c["high"]["exists_from"]), (ts(23, 30, 19), ts(1, 0, 20)))

    def test_90m_cycle_over_the_maintenance_break_starts_at_the_1800_reopen(self):
        start = ts(18, 0)                                                # 18:00 .. 19:15: only the reopen hour is in the cycle
        lv = self.run_chart(start, ts(19, 30))
        c = by(lv, "cycle", "90m", "high")
        self.assertEqual([(l["label"], l["price"], l["time"], l["exists_from"]) for l in c],
                         [("90m 17:30", 1000, ts(17, 30), ts(19, 0))])

    def test_cycle_with_an_empty_first_minute_is_still_a_level(self):
        # data starts 18:00, so it covers the 19:00 cycle; no trade at 19:00; first bar in the window is 19:01
        times = [t for t in range(ts(18, 0), ts(20, 30), 60) if t != ts(19, 0)]
        cs = [(t, 101, 200, 50, 100) for t in times]
        lv = liquidity(cs, "1m", {}, "4h", tick=0.25)
        c = [l for l in by(lv, "cycle", "90m", "high") if l["label"] == "90m 19:00"]
        self.assertEqual([(l["price"], l["exists_from"]) for l in c], [(200, ts(20, 30))])
        # 17:30-19:00 cycle, data covers the 18:00 reopen (bars from 16:00), no trade at 18:00
        times = ([t for t in range(ts(16, 0), ts(17, 0), 60)] +
                 [t for t in range(ts(18, 1), ts(19, 0), 60)])
        cs = [(t, 101, 300 if t == ts(18, 30) else 200, 50, 100) for t in times]
        lv = liquidity(cs, "1m", {}, "4h", tick=0.25)
        c = [l for l in by(lv, "cycle", "90m", "high") if l["label"] == "90m 17:30"]
        self.assertEqual([(l["price"], l["time"], l["exists_from"]) for l in c],
                         [(300, ts(17, 30), ts(19, 0))])

    def test_90m_cycle_whose_start_is_not_covered_is_dropped(self):
        lv = self.run_chart(ts(1, 15), ts(4, 30))                       # data begins 01:15, after the 01:00 cycle start
        self.assertEqual(self.labels(lv, "90m"), ["90m 02:30"])

    def test_4h_cycles_keep_the_two_most_recent_completed(self):
        lv = self.run_chart(ts(18, 0, 19), ts(10, 0, 20))                # cycles 18, 22, 02, 06 have all ended at 10:00
        self.assertEqual(self.labels(lv, "4h"), ["4h 02:00", "4h 06:00"])
        self.assertEqual({l["label"]: l["exists_from"] for l in by(lv, "cycle", "4h", "high")},
                         {"4h 02:00": ts(6, 0, 20), "4h 06:00": ts(10, 0, 20)})
        lv = self.run_chart(ts(18, 0, 19), ts(6, 0, 20))                 # at 06:00 the last two ended are 22:00 and 02:00
        self.assertEqual(self.labels(lv, "4h"), ["4h 02:00", "4h 22:00"])

    def test_6h_cycles_align_to_1800_0000_0600_1200(self):
        lv = self.run_chart(ts(18, 0, 19), ts(6, 0, 20))                 # 18:00-00:00 and 00:00-06:00 have ended
        self.assertEqual(self.labels(lv, "6h"), ["6h 00:00", "6h 18:00"])
        self.assertEqual({l["label"]: l["exists_from"] for l in by(lv, "cycle", "6h", "high")},
                         {"6h 18:00": ts(0, 0, 20), "6h 00:00": ts(6, 0, 20)})
        lv = self.run_chart(ts(18, 0, 19), ts(18, 0, 20))                # four cycles ended: the last two stay
        self.assertEqual(self.labels(lv, "6h"), ["6h 06:00", "6h 12:00"])

    def test_90m_cycles_cover_the_current_and_the_prior_session_only(self):
        start = ts(0, 0, 19)                                             # Mon Oct 19 00:00 .. Wed Oct 21 09:15
        lv = self.run_chart(start, ts(9, 30, 21))
        ex = sorted(l["exists_from"] for l in by(lv, "cycle", "90m", "high"))
        self.assertEqual((ex[0], ex[-1], len(ex)), (ts(19, 0, 19), ts(8, 30, 21), 26))   # from the prior session's 18:00 open
        lv = self.run_chart(start, ts(19, 0, 21))                        # the Oct 22 session has opened at 18:00 Oct 21
        ex = sorted(l["exists_from"] for l in by(lv, "cycle", "90m", "high"))
        self.assertEqual((ex[0], ex[-1]), (ts(19, 0, 20), ts(19, 0, 21)))                # Oct 20's session is gone

    def test_cycle_levels_use_the_smt_cycle_boundaries(self):
        from ict_blocks import smt_cycle as S
        lv = self.run_chart(ts(0, 0, 19), ts(10, 0, 21))
        n = 0
        for l in by(lv, "cycle"):
            length = {"90m": 90, "4h": 240, "6h": 360}[l["group"]]
            _, s, e = S._cycle(l["time"], length)
            self.assertEqual((s, e), (l["time"], l["exists_from"]))
            n += 1
        self.assertGreater(n, 0)

    def test_cycle_sweep_follows_the_plain_sweep_rule(self):
        rows = [(120, 100)] + [(110, 100)] * 6 + [(120, 100), (120.25, 100), (110, 100), (110, 99.75), (110, 100)]
        lv = self.run_chart(ts(1, 0), None, rows)                        # 01:00 .. 03:45
        c = {l["side"]: l for l in by(lv, "cycle", "90m") if l["label"] == "90m 01:00"}
        self.assertEqual((c["high"]["state"], c["high"]["swept_time"]), ("swept", ts(3, 0)))       # 120 at 02:45 is equal: no sweep
        self.assertEqual([(s["time"], s["session"]) for s in c["high"]["sweeps"]], [(ts(3, 0), "ETH")])
        self.assertEqual((c["low"]["state"], c["low"]["swept_time"]), ("swept", ts(3, 30)))        # 100 at 03:15 is equal: no sweep
        self.assertEqual([l["state"] for l in liquidity_at(lv, ts(3, 0)) if l["label"] == "90m 01:00" and l["side"] == "high"],
                         ["resting"])                                    # at the sweeping candle's open it still rested

    def test_expired_unswept_cycle_level_is_dropped_but_a_swept_one_is_kept(self):
        start = ts(18, 0, 19)                                            # 4h 18:00 expires at 06:00 (end of the 02:00 cycle)
        rows = narrowing(nbars(start, ts(10, 0, 20)))
        rows[2] = (1100, 100.5)                                          # 18:30 sits in the 18:00 cycle
        rows[3] = (1099, 100.75)
        lv = liquidity(bars15(rows, start), "15m", {}, "4h", tick=0.25)
        # the 18:00 cycle's high (1100) is never exceeded, so it is unswept and expired: not returned
        self.assertNotIn("4h 18:00", self.labels(lv, "4h"))
        rows[30] = (1101, 130)                                           # 01:30 trades above it before 06:00
        lv = liquidity(bars15(rows, start), "15m", {}, "4h", tick=0.25)
        kept = [l for l in by(lv, "cycle", "4h", "high") if l["label"] == "4h 18:00"]
        self.assertEqual([(l["price"], l["state"], l["swept_time"]) for l in kept], [(1100, "swept", start + 30 * 900)])
        self.assertNotIn("expired", {l["state"] for l in lv})

    def test_cycle_levels_are_not_equal_highs_lows_members(self):
        lv = self.run_chart(ts(1, 0), ts(5, 30))
        self.assertEqual({l["group"] for l in by(lv, "equal")} & {"90m", "4h", "6h"}, set())


def _canon(levels):
    """Comparable snapshot of an as-of list (prices, times, state; not object identity)."""
    rows = []
    for l in levels:
        ident = l.get("ident")
        if isinstance(ident, frozenset):
            ident = tuple(sorted(map(str, ident)))
        rows.append((l["source"], l["group"], l["side"], l["price"], l["exists_from"], l["expires"],
                     l["label"], l["state"], l["swept_time"], l.get("orderflow_tf"), l.get("tag"), l.get("prior"),
                     ident))
    return sorted(rows)


class AsOfNoLookahead(unittest.TestCase):
    """liquidity_at(data, t) must equal liquidity_at(data truncated to t, t); later bars must not change the list."""

    def test_liquidity_at_with_future_data_equals_truncated_data(self):
        # 4h 18:00 exists from 22:00 and expires unswept at 06:00 (end of the 02:00 cycle).
        # As of 02:00 it is still resting; data running to 10:00 would drop it from a full-run list.
        start, mid, end = ts(18, 0, 19), ts(2, 0, 20), ts(10, 0, 20)
        rows = narrowing(nbars(start, end))
        # after the 06:00 expiry, trade through the 18:00 high: a future print, not a sweep (it expired first)
        rows[nbars(start, ts(6, 0, 20)) + 2] = (1100, 130)            # 06:30
        full = bars15(rows, start)
        trunc = [c for c in full if c[0] < mid]
        kw = dict(tf="15m", htf={}, orderflow_tf="4h", tick=0.25)
        a = liquidity_at(full, mid, **kw)
        b = liquidity_at(trunc, mid, **kw)
        self.assertEqual(_canon(a), _canon(b))
        self.assertEqual(_canon(resting_at(full, mid, **kw)), _canon(resting_at(trunc, mid, **kw)))
        # the 18:00 cycle high is resting at mid (future expiry, and the later print, must not take it off the list)
        self.assertEqual([l["state"] for l in a if l["label"] == "4h 18:00" and l["side"] == "high"], ["resting"])
        # contrast: a full run to 10:00 has already dropped the unswept-then-expired level
        lv_full = liquidity(full, "15m", {}, "4h", tick=0.25)
        self.assertEqual([l["label"] for l in by(lv_full, "cycle", "4h", "high") if l["label"] == "4h 18:00"], [])
        # snapshot of that full-run list would miss it; the truncated as-of path is the one that must be used
        self.assertEqual([l for l in liquidity_at(lv_full, mid) if l["label"] == "4h 18:00" and l["side"] == "high"], [])


if __name__ == "__main__":
    unittest.main()
