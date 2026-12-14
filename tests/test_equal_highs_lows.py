import os, sys, unittest, datetime as dt
from ict_blocks import equal_highs_lows as E
from ict_blocks.equal_highs_lows import equal_highs_lows as ehl, groups_for, clusters_at, aggregate
from ict_blocks.order_block_2016 import ET

STEP = 300


def ts(h, m=0, day=19):
    return int(dt.datetime(2026, 10, day, h, m, tzinfo=ET).timestamp())


def chart(items, start=None, step=STEP):
    """items: a high (low = high - 10, so every candle has range 10 and the 10% tolerance is exactly 1.0), or a tuple
    (high, low) / (high, low, close). Returns 5-tuples (time, open, high, low, close) from `start` (default Mon 10:00 ET)."""
    t = ts(10) if start is None else start
    out = []
    for it in items:
        h, l, c = (it, it - 10, it - 3) if not isinstance(it, tuple) else (it + (None,) * (3 - len(it)))
        c = (l + 2) if c is None else c
        out.append((t, l + 5, h, l, c))
        t += step
    return out


def eh(*a, **k):
    """the equal-highs clusters only (the flat baseline candles also make equal lows between peaks)."""
    return [x for x in ehl(*a, **k) if x["side"] == "high"]


def own(c, group="5m"):
    """only the clusters of one group (a 5m chart also has 1h and 4h swing groups, which fall back to fewer than 30 candles)."""
    return [x for x in c if x["group"] == group]


def clusters(items, **kw):
    return eh(chart(items, kw.pop("start", None)), kw.pop("tf", "5m"), kw.pop("htf", {}), tick=0.25, **kw)


FILL = [100] * 40          # 40 flat candles: highs collapse into one run, no swings; average range 10 -> tolerance 1.0


def end_of_confirming(cs, swing_index):
    """open time of the candle after the one that confirms the swing (the swing's following run starts at +1)."""
    return cs[swing_index + 1][0] + STEP


class Pairs(unittest.TestCase):
    def test_basic_cluster_and_output(self):
        items = FILL + [105, 100, 100, 104, 100, 100]
        cs = chart(items)
        c = eh(cs, "5m", {}, tick=0.25)
        self.assertEqual(len(c), 1)
        c = c[0]
        self.assertEqual((c["side"], c["group"], c["price"], c["state"], c["source"], c["label"]),
                         ("high", "5m", 105, "resting", "equal", "equal highs"))
        self.assertEqual([(m["price"], m["time"]) for m in c["members"]], [(105, cs[40][0]), (104, cs[43][0])])
        self.assertEqual(c["exists_from"], end_of_confirming(cs, 43))      # the confirming candle has completed
        self.assertEqual((c["swept_time"], c["sweeps"], c["tolerance"]), (None, [], 1.0))
        self.assertEqual(c["expires"], cs[40 + 120][0] if len(cs) > 160 else None)

    def test_tolerance_boundary_inclusive(self):
        self.assertEqual(len(clusters(FILL + [105, 100, 100, 104, 100, 100])), 1)       # 1.00 apart = the tolerance
        self.assertEqual(len(clusters(FILL + [105, 100, 100, 103.75, 100, 100])), 0)    # 1.25 apart
        self.assertEqual(len(clusters(FILL + [105, 100, 100, 104.75, 100, 100])), 1)

    def test_exactly_equal_highs_separated_by_a_lower_candle(self):
        self.assertEqual(len(clusters(FILL + [105, 100, 105, 100])), 1)

    def test_later_higher_high_has_swept_the_earlier_one(self):
        self.assertEqual(len(clusters(FILL + [105, 100, 100, 106, 100, 100])), 0)     # relative equal needs a lower/equal later high
        self.assertEqual(len(clusters(FILL + [105, 100, 100, 105.25, 100, 100])), 0)  # one tick above is a sweep

    def test_member_swept_by_a_non_swing_candle_does_not_count(self):
        self.assertEqual(len(clusters(FILL + [105, 100, 105.25, 108, 100, 104.5, 100])), 0)
        self.assertEqual(len(clusters(FILL + [105, 100, 104.5, 100])), 1)                # same without the sweeping candles

    def test_two_different_candles_needed(self):
        self.assertEqual(len(clusters(FILL + [105, 100, 100])), 0)
        self.assertEqual(len(clusters(FILL + [105, 105, 100, 100])), 0)                   # equal adjacent highs are one swing candle

    def test_level_is_highest_member_lows_mirror(self):
        cs = chart(FILL + [105, 100, 100, 104.5, 100, 100, 104, 100, 100])
        mirror = [(t, 200 - o, 200 - l, 200 - h, 200 - c) for (t, o, h, l, c) in cs]
        h = eh(cs, "5m", {}, tick=0.25)
        l = [x for x in ehl(mirror, "5m", {}, tick=0.25) if x["side"] == "low"]
        self.assertEqual(len(h), 1)
        self.assertEqual(len(l), 1)
        self.assertEqual((h[0]["price"], len(h[0]["members"])), (105, 3))
        self.assertEqual((l[0]["side"], l[0]["price"], len(l[0]["members"])), ("low", 95, 3))
        self.assertEqual(l[0]["exists_from"], h[0]["exists_from"])

    def test_three_members_are_one_cluster_that_replaces_the_pair(self):
        cs = chart(FILL + [105, 100, 100, 104.5, 100, 100, 104, 100, 100])
        c = eh(cs, "5m", {}, tick=0.25)
        self.assertEqual(len(c), 1)
        self.assertEqual((c[0]["price"], [m["price"] for m in c[0]["members"]]), (105, [105, 104.5, 104]))
        self.assertEqual(c[0]["exists_from"], end_of_confirming(cs, 46))                  # completes with the last member

    def test_overlapping_clusters_all_valid(self):
        # range 30 -> tolerance 3.0. 100, 98, 96: {100, 98} and {98, 96} overlap on 98; 96 is 4 below 100.
        items = [(90, 60)] * 40 + [(100, 70), (90, 60), (98, 68), (90, 60), (96, 66), (90, 60), (90, 60)]
        c = eh(chart(items), "5m", {}, tick=0.25)
        got = sorted(tuple(m["price"] for m in x["members"]) for x in c)
        self.assertEqual(got, [(98, 96), (100, 98)])
        self.assertEqual(sorted(x["price"] for x in c), [98, 100])

    def test_run_inside_a_larger_run_is_not_a_second_cluster(self):
        items = [(90, 60)] * 40 + [(100, 70), (90, 60), (99, 69), (90, 60), (98, 68), (90, 60), (90, 60)]
        c = eh(chart(items), "5m", {}, tick=0.25)
        self.assertEqual([tuple(m["price"] for m in x["members"]) for x in c], [(100, 99, 98)])

    def test_clusters_at_runs(self):
        ms = [dict(price=p, ident=i) for i, p in enumerate([100, 98, 96, 90])]
        runs = clusters_at(ms, "high", 3.0, None)
        self.assertEqual([[m["price"] for m in r] for r in runs], [[100, 98], [98, 96], [90]])
        runs = clusters_at(ms, "high", 4.0, None)
        self.assertEqual([[m["price"] for m in r] for r in runs], [[100, 98, 96], [90]])
        lows = clusters_at(ms, "low", 2.0, None)
        self.assertEqual([[m["price"] for m in r] for r in lows], [[90], [96, 98], [98, 100]])

    def test_tolerance_window_excludes_the_confirming_candle(self):
        # Trader's choice: the window ends one candle before the confirming candle. The confirming candle has range 410:
        # included it would give (29*10 + 410)/30 -> 2.33 -> 3 (a gap of 2.75 would cluster); excluded it stays 1.0.
        items = FILL + [105, 100, 100, 102.25, (100, -310), 100, 100]
        self.assertEqual(len(clusters(items)), 0)
        # the same wide candle ONE candle earlier is inside the window: tolerance 2.33 -> rounded up to 3, 2.75 clusters
        items = FILL + [105, 100, (100, -310), 102.25, 100, 100]
        c = clusters(items)
        self.assertEqual((len(c), c[0]["tolerance"]), (1, 3.0))
        self.assertEqual(len(clusters(FILL + [105, 100, 100, 102.25, 100, 100, 100])), 0)    # normal range: tolerance 1.0

    def test_tolerance_is_rounded_up_to_the_next_whole_point(self):
        # range 12.5 on every candle -> 10% = 1.25 -> 2.0; a gap of 2.0 clusters, 2.25 does not
        def run(gap):
            items = [(90, 77.5)] * 40 + [(100, 87.5), (90, 77.5), (90, 77.5), (100 - gap, 87.5 - gap), (90, 77.5), (90, 77.5)]
            return clusters(items)
        c = run(2.0)
        self.assertEqual((len(c), c[0]["tolerance"]), (1, 2.0))
        self.assertEqual(len(run(2.25)), 0)

    def test_fewer_than_30_candles_average_what_exists(self):
        # decision 6: fewer than 30 completed candles -> average the ones that exist, at least 5
        c = own(clusters([100] * 20 + [105, 100, 100, 104, 100, 100]))
        self.assertEqual(len(c), 1)
        self.assertEqual(c[0]["tolerance"], 1.0)                                  # 10% of the average range 10
        # the average is over the candles that exist before the confirming candle: 8 flat (range 10), then 105, 100, 100,
        # a wide candle (range 110) and the swing candle 103.75 just before the confirming candle: 12 candles, tolerance
        # 0.1 * (11*10 + 110)/12 = 1.83 -> rounded up to 2.0 (not divided by 30)
        items = [100] * 8 + [105, 100, (100, -10), 103.75, 100, 100]
        cs = chart(items)
        c = own(eh(cs, "5m", {}, tick=0.25))
        self.assertEqual(len(c), 1)
        n = len(items) - 2
        self.assertAlmostEqual(0.1 * (10 * (n - 1) + 110) / n, 1.8333, places=3)
        self.assertEqual(c[0]["tolerance"], 2.0)

    def test_swing_group_needs_5_candles_before_the_confirming_candle(self):
        # two swing highs need a lower candle before the first, one between them and one after the second (the confirming
        # candle). The confirming candle is no longer counted, so 5 candles BEFORE it are needed: 6 candles in all.
        c = own(clusters([100, 100, 105, 100, 104, 100]))
        self.assertEqual((len(c), c[0]["tolerance"]), (1, 1.0))
        self.assertEqual(own(clusters([100, 105, 100, 104, 100])), [])        # only 4 candles before the confirming one
        self.assertEqual(own(clusters([105, 100, 104, 100])), [])             # the first is not a swing: nothing before it

    def test_four_hour_group_near_the_start_of_the_data(self):
        # 4h swings on 4h candles: 5 completed 4h candles exist before the confirming one (fewer than 30, at least 5)
        hours = [100, 100, 105, 100, 104, 100, 100]
        c = [x for x in eh(chart(hours, step=4 * 3600, start=ts(18, 0, 18)), "4h", {}, tick=0.25) if x["group"] == "4h"]
        self.assertEqual((len(c), c[0]["tolerance"]), (1, 1.0))
        hours = [100, 105, 100, 104, 100, 100]                                # only 4 before the confirming candle
        c = [x for x in eh(chart(hours, step=4 * 3600, start=ts(18, 0, 18)), "4h", {}, tick=0.25) if x["group"] == "4h"]
        self.assertEqual(c, [])


class Rounding(unittest.TestCase):
    """The tolerance function itself: window end, minimum and the round-up to the next whole point."""

    def fn(self, ranges, group="D", frac_group=None):
        end = ts(10)
        n = len(ranges)
        d = [dict(time=end - (n - i) * 86400, high=1000 + r, low=1000, end=end - (n - 1 - i) * 86400)
             for i, r in enumerate(ranges)]
        ctx = E.Ctx(chart(FILL), "5m", {"D": d}, 0.25)
        return E._tolerance_fn(ctx, group), d

    def test_exact_integer_stays_put(self):
        f, d = self.fn([20.0] * 8)                                           # 10% of 20 = 2.0 exactly
        self.assertEqual(f(d[-1]["end"] + 1), 2.0)

    def test_1_705_becomes_2(self):
        f, d = self.fn([17.05] * 8)
        self.assertEqual(f(d[-1]["end"] + 1), 2.0)

    def test_float_noise_does_not_round_up(self):
        f, d = self.fn([20.000000001] * 8)                                   # 2.0000000001
        self.assertEqual(f(d[-1]["end"] + 1), 2.0)
        f, d = self.fn([0.7 + 0.1 + 19.2 + 0.0000000000000036] * 8)          # 20.000000000000004 from float arithmetic
        self.assertEqual(f(d[-1]["end"] + 1), 2.0)
        f, d = self.fn([20.001] * 8)                                         # a real excess rounds up
        self.assertEqual(f(d[-1]["end"] + 1), 3.0)

    def test_session_tolerance_rounds_up_too(self):
        f, d = self.fn([90.0] * 8, "sess")                                   # 5% of 90 = 4.5 -> 5
        self.assertEqual(f(d[-1]["end"] + 1), 5.0)
        f, d = self.fn([80.0] * 8, "sess")                                   # 5% of 80 = 4.0 stays 4
        self.assertEqual(f(d[-1]["end"] + 1), 4.0)

    def test_window_ends_before_the_candle_completing_at_T(self):
        f, d = self.fn([10.0] * 7 + [1000.0])
        self.assertEqual(f(d[-1]["end"]), 1.0)                               # last candle completes at T: excluded
        self.assertEqual(f(d[-1]["end"] + 1), 14.0)                          # one second later it counts: (7*10+1000)/8 = 133.75 -> 13.4 -> 14
        f, d = self.fn([10.0] * 5)
        self.assertEqual(f(d[-1]["end"]), None)                              # only 4 before the confirming candle
        self.assertEqual(f(d[-1]["end"] + 1), 1.0)


class Expiry(unittest.TestCase):
    def pat(self, gap, tail=140):
        return FILL + [105] + [100] * (gap - 1) + [104] + [100] * tail

    def test_expiry_time_is_second_newest_member_aging_out(self):
        cs = chart(self.pat(20, tail=99))                           # 160 candles: ends one candle before the expiry candle
        c = own(eh(cs, "5m", {}, tick=0.25))
        self.assertEqual(len(c), 1)
        self.assertIsNone(c[0]["expires"])
        cs = chart(self.pat(20, tail=100))                          # the expiry candle (index 40 + 120) is now in the data
        self.assertEqual(own(eh(cs, "5m", {}, tick=0.25)), [])      # expired unswept: no longer tracked, not returned
        base = self.pat(20)                                         # swept at index 90, before the expiry: kept, with its expiry time
        cs = chart(base[:90] + [(105.25, 95)] + base[91:])
        c = own(eh(cs, "5m", {}, tick=0.25))
        self.assertEqual((len(c), c[0]["expires"], c[0]["state"]), (1, cs[40 + 120][0], "swept"))

    def test_expired_cluster_is_not_returned_and_no_state_is_expired(self):
        cs = chart(self.pat(20))                                    # data runs far past the expiry, never swept
        out = eh(cs, "5m", {}, tick=0.25)
        self.assertEqual(own(out), [])
        self.assertTrue(all(l["state"] in ("resting", "swept") for l in out))
        for l in out:                                               # members too: only two states anywhere
            self.assertTrue(all(m["state"] in ("resting", "swept") for m in l["members"]))

    def test_three_members_expire_with_the_second_newest(self):
        pat = FILL + [105] + [100] * 19 + [104.5] + [100] * 19 + [104]
        cs = chart(pat + [100] * 99)                                # data ends one candle before the expiry candle (60 + 120)
        c = own(eh(cs, "5m", {}, tick=0.25))
        self.assertEqual(len(c), 1)
        self.assertEqual([m["price"] for m in c[0]["members"]], [105, 104.5, 104])
        self.assertIsNone(c[0]["expires"])
        cs = chart(pat + [100] * 100)                               # members at 40, 60, 80: the one at 60 is second newest
        self.assertEqual(cs[60 + 120][0], cs[-1][0])
        self.assertEqual(own(eh(cs, "5m", {}, tick=0.25)), [])      # expired at index 180: not returned
        rows = pat + [100] * 100
        cs = chart(rows[:120] + [(105.25, 95)] + rows[121:])        # swept at 120, before the expiry
        c = own(eh(cs, "5m", {}, tick=0.25))
        self.assertEqual((len(c), c[0]["expires"], c[0]["state"]), (1, cs[60 + 120][0], "swept"))

    def test_still_live_at_the_last_candle_is_resting(self):
        c = eh(chart(self.pat(20, tail=60)), "5m", {}, tick=0.25)
        self.assertEqual((c[0]["state"], c[0]["expires"]), ("resting", None))              # expiry candle not in the data yet

    def test_expiry_boundary_for_a_late_member(self):
        # older member at index 40; a newer member at 40+117 still finds it within the last 120 candles; at 40+118 it is out.
        late = lambda gap: FILL + [105] + [100] * (gap - 1) + [104] + [100] * 2     # data ends before the expiry candle (160)
        self.assertEqual(len(eh(chart(late(117)), "5m", {}, tick=0.25)), 1)
        self.assertEqual(len(eh(chart(late(118)), "5m", {}, tick=0.25)), 0)

    def test_sweep_before_expiry_is_a_sweep_after_expiry_is_not(self):
        base = FILL + [105] + [100] * 19 + [104] + [100] * 140
        cs = chart(base[:-1] + [(105.25, 95)])                     # the last candle sweeps at index 40+20+140-1... after expiry
        self.assertEqual(own(eh(cs, "5m", {}, tick=0.25)), [])      # it expired first: dropped, not recorded as swept or expired
        cs = chart(base[:90] + [(105.25, 95)] + base[91:])          # sweep at index 90: inside the live window (expires at 160)
        c = eh(cs, "5m", {}, tick=0.25)[0]
        self.assertEqual((c["state"], c["swept_time"]), ("swept", cs[90][0]))


class Sweeps(unittest.TestCase):
    base = FILL + [105, 100, 100, 104, 100, 100]

    def with_sweep(self, high, close=None, at=None, start=None):
        cs = chart(self.base + [(high, high - 10, close)], start)
        return eh(cs, "5m", {}, tick=0.25), cs

    def test_touch_is_not_a_sweep_one_tick_is(self):
        c, _ = self.with_sweep(105)
        self.assertEqual(c[0]["state"], "resting")
        c, cs = self.with_sweep(105.25)
        self.assertEqual((c[0]["state"], c[0]["swept_time"]), ("swept", cs[-1][0]))

    def test_close_beyond_on_the_level_or_back_inside_sweep_identically(self):
        res = []
        for close in (105.25, 105, 100):          # close beyond the level, exactly on it, back inside
            c, _ = self.with_sweep(105.5, close)
            res.append([(x["state"], x["swept_time"], x["sweeps"], x["price"]) for x in c])
        self.assertEqual(res[0], res[1])
        self.assertEqual(res[1], res[2])
        self.assertEqual(res[0][0][0], "swept")

    def test_only_time_high_and_low_are_read(self):
        cs = chart(self.base + [(105.5, 95.5, 105.25)])
        scrambled = [(t, 0, h, l, 12345) for (t, o, h, l, c) in cs]
        self.assertEqual(ehl(cs, "5m", {}, tick=0.25), ehl(scrambled, "5m", {}, tick=0.25))

    def eth_rth_chart(self, sweeps):
        """5m candles from 04:00 ET: 40 flat, the cluster (105 at 07:20, 104 at 07:35, exists from 07:45), then flat to 09:50.
        `sweeps` is a list of (hour, minute) candles that trade to 106."""
        rows = list(chart([100] * 40 + [105, 100, 100, 104, 100, 100] + [100] * 24, start=ts(4)))
        idx = lambda h, m: (h * 60 + m - 240) // 5
        for (h, m) in sweeps:
            t = rows[idx(h, m)][0]
            rows[idx(h, m)] = (t, 100, 106, 96, 100)
        return rows

    def test_first_sweep_in_eth_consumes_the_level(self):
        c = eh(self.eth_rth_chart([(9, 25), (9, 35)]), "5m", {}, tick=0.25)[0]     # ETH sweep at 09:25, RTH one at 09:35
        self.assertEqual(c["exists_from"], ts(7, 45))
        self.assertEqual(c["swept_time"], ts(9, 25))
        self.assertEqual([(s["time"], s["session"]) for s in c["sweeps"]], [(ts(9, 25), "ETH")])      # one sweep: it consumed the level

    def test_first_sweep_in_rth_consumes_the_level(self):
        c = eh(self.eth_rth_chart([(9, 30)]), "5m", {}, tick=0.25)[0]
        self.assertEqual([(s["time"], s["session"]) for s in c["sweeps"]], [(ts(9, 30), "RTH")])
        self.assertEqual(c["state"], "swept")

    def test_a_sweep_before_the_level_exists_is_not_a_sweep(self):
        c = eh(self.eth_rth_chart([(7, 25)]), "5m", {}, tick=0.25)       # 07:25 candle is before the second member is confirmed
        self.assertEqual(c, [])                                          # it swept the first member: no cluster at all
        c = eh(self.eth_rth_chart([(7, 40)]), "5m", {}, tick=0.25)       # 07:40 candle: the 105 member is swept before 07:45 completes the cluster
        self.assertEqual(c, [])
        c = eh(self.eth_rth_chart([(7, 45)]), "5m", {}, tick=0.25)       # the candle that opens when the cluster completes sweeps it:
        self.assertEqual(c, [])                                          # it never rests, so the cluster is not reported (trader's choice)

    def test_cluster_swept_by_the_very_first_bar_is_dropped(self):
        # Trader's choice: swept by the first bar opening at or after exists-from: never rests, not reported
        rows = self.eth_rth_chart([(7, 45)])
        self.assertEqual(eh(rows, "5m", {}, tick=0.25), [])
        # the members' own sweep state is not touched: the swept members are simply not in any reported cluster
        self.assertEqual([x for x in ehl(rows, "5m", {}, tick=0.25) if x["price"] in (105, 104)], [])

    def test_cluster_swept_on_the_second_bar_is_kept_as_swept(self):
        c = eh(self.eth_rth_chart([(7, 50)]), "5m", {}, tick=0.25)       # rests for the 07:45 bar, swept by the 07:50 bar
        self.assertEqual(len(c), 1)
        self.assertEqual((c[0]["exists_from"], c[0]["state"], c[0]["swept_time"]), (ts(7, 45), "swept", ts(7, 50)))
        self.assertEqual([(s["time"], s["session"]) for s in c[0]["sweeps"]], [(ts(7, 50), "ETH")])

    def test_first_bar_not_swept_is_not_dropped_when_a_later_bar_sweeps(self):
        c = eh(self.eth_rth_chart([(9, 25)]), "5m", {}, tick=0.25)
        self.assertEqual((len(c), c[0]["state"]), (1, "swept"))

    def test_cluster_swept_on_the_second_bar_keeps_members_state(self):
        c = eh(self.eth_rth_chart([(7, 50)]), "5m", {}, tick=0.25)[0]
        self.assertEqual([(m["price"], m["state"], m["swept_time"]) for m in c["members"]],
                         [(105, "swept", ts(7, 50)), (104, "swept", ts(7, 50))])

    def test_cluster_swept_state_is_independent_of_its_members(self):
        # the last candle trades above the lower member (104) but not above the cluster level (105)
        cs = chart(self.base + [(104.5, 94.5)])
        c = eh(cs, "5m", {}, tick=0.25)[0]
        self.assertEqual(c["state"], "resting")
        self.assertEqual([(m["price"], m["state"]) for m in c["members"]], [(105, "resting"), (104, "swept")])
        self.assertEqual(c["members"][1]["swept_time"], cs[-1][0])
        cs = chart(self.base + [(105.25, 95.25)])
        c = eh(cs, "5m", {}, tick=0.25)[0]
        self.assertEqual([m["state"] for m in c["members"]], ["swept", "swept"])
        self.assertEqual(c["state"], "swept")


class Groups(unittest.TestCase):
    def test_groups_used_by_chart_timeframe(self):
        tail = ["D", "W", "M", "sess"]
        self.assertEqual(groups_for("1m"), ["1m", "1h", "4h"] + tail)
        self.assertEqual(groups_for("5m"), ["5m", "1h", "4h"] + tail)          # page: a 5m chart uses 5m, 1h and 4h swings
        self.assertEqual(groups_for("15m"), ["15m", "1h", "4h"] + tail)
        self.assertEqual(groups_for("30m"), ["30m", "1h", "4h"] + tail)
        self.assertEqual(groups_for("1h"), ["1h", "4h"] + tail)                # page: a 1h chart uses 1h, 4h swings
        self.assertEqual(groups_for("4h"), ["4h"] + tail)                      # page: a 4h chart does not add a second 4h group

    def test_unsupported_chart_timeframe(self):
        with self.assertRaises(ValueError):
            eh(chart(FILL), "D", {})

    def hourly(self, hours, start=None):
        """5m candles, 12 per hour, each hour flat: high = the hour's high, range 10."""
        items = [h for h in hours for _ in range(12)]
        return chart(items, start=start if start is not None else ts(10))

    def test_one_hour_group_on_a_5m_chart_and_a_1h_chart(self):
        hours = [100] * 40 + [105, 100, 100, 104, 100, 100]
        cs5 = self.hourly(hours)
        c = eh(cs5, "5m", {}, tick=0.25)
        by = {x["group"]: x for x in c}
        self.assertIn("1h", by)
        self.assertEqual((by["1h"]["price"], by["1h"]["tolerance"]), (105, 1.0))
        # 1h swing at hour 40 (10:00 + 40h), second at hour 43; the confirming 1h candle is hour 44; it completes at hour 45
        self.assertEqual(by["1h"]["exists_from"], ts(10) + 45 * 3600)
        cs1 = chart(hours, step=3600)
        c1 = eh(cs1, "1h", {}, tick=0.25)
        self.assertEqual([x["group"] for x in c1], ["1h"])                     # one 1h group on a 1h chart
        self.assertEqual((c1[0]["price"], c1[0]["exists_from"]), (105, ts(10) + 45 * 3600))

    def test_no_four_hour_group_on_a_four_hour_chart(self):
        hours = [100] * 40 + [105, 100, 100, 104, 100, 100]
        c = eh(chart(hours, step=4 * 3600, start=ts(10)), "4h", {}, tick=0.25)
        self.assertEqual([x["group"] for x in c], ["4h"])

    def test_aggregate_anchors_at_1800_et_and_drops_partial_buckets(self):
        bars = [(ts(18) + i * 3600, 10 + i, i) for i in range(10)]     # 18:00 .. 03:00
        agg = aggregate(bars, 240, ts(18) + 10 * 3600)
        self.assertEqual([(c["time"], c["high"], c["low"]) for c in agg], [(ts(18), 13, 0), (ts(22), 17, 4)])   # 02:00-06:00 not finished
        agg = aggregate([(ts(19), 1, 0), (ts(20), 2, 1)], 240, ts(21))
        self.assertEqual(agg, [])                                      # first bucket not covered from its start (18:00)


def daily(n, spec=None, last_end=None):
    """n completed daily candles, range 100 each, highs spaced 50 apart unless spec {index: high} overrides; the last one ends at last_end."""
    last_end = last_end if last_end is not None else ts(10)
    out = []
    for i in range(n):
        end = last_end - (n - 1 - i) * 86400
        h = (spec or {}).get(i, 1000 + i * 50)
        out.append(dict(time=end - 86400, high=h, low=h - 100, end=end))
    return out


class Other(unittest.TestCase):
    def test_same_timeframe_only_no_mixed_clusters(self):
        # one 5m swing high 105 and a daily high 105.5 (daily tolerance 10): no cluster, in either group
        d = daily(35, {30: 105.5})
        c = eh(chart(FILL + [105, 100, 100]), "5m", {"D": d}, tick=0.25)
        self.assertEqual(c, [])
        # two daily highs within tolerance cluster inside D, and nothing else
        d = daily(35, {30: 105.5, 33: 100.5})
        c = eh(chart(FILL + [105, 100, 100]), "5m", {"D": d}, tick=0.25)
        self.assertEqual([(x["group"], x["price"]) for x in c], [("D", 105.5)])

    def test_daily_cluster_tolerance_is_10_percent_of_average_daily_range(self):
        for diff, n in ((10, 1), (10.25, 0)):
            d = daily(35, {30: 1000, 33: 1000 - diff})
            c = eh(chart(FILL), "5m", {"D": d}, tick=0.25)
            self.assertEqual(len([x for x in c if x["group"] == "D"]), n, diff)

    def test_daily_cluster_level_is_the_highest_and_not_expired_while_in_the_last_20(self):
        d = daily(35, {30: 1000, 33: 995})
        c = [x for x in eh(chart(FILL), "5m", {"D": d}, tick=0.25) if x["group"] == "D"][0]
        self.assertEqual((c["price"], c["expires"], c["exists_from"], c["state"]), (1000, None, d[33]["end"], "resting"))
        self.assertEqual([m["price"] for m in c["members"]], [1000, 995])

    def test_daily_member_swept_in_prior_bars_does_not_count(self):
        d = daily(35, {30: 1000, 33: 995})
        prior = [(d[30]["end"] + 3600, 1001, 900)]                      # trades above 1000 after that candle completed
        c = eh(chart(FILL), "5m", {"D": d}, tick=0.25, prior_bars=prior)
        self.assertEqual([x for x in c if x["group"] == "D"], [])

    def test_daily_fewer_than_30_candles_average_what_exists_minimum_5(self):
        def run(n, a, b, **kw):
            d = daily(n, {a: 1000, b: 1000 - kw.get("diff", 5)})
            return [x for x in eh(chart(FILL), "5m", {"D": d}, tick=0.25) if x["group"] == "D"]
        c = run(25, 20, 23)                                              # 24 completed candles before the confirming one, range 100
        self.assertEqual([(x["price"], x["tolerance"]) for x in c], [(1000, 10.0)])
        self.assertEqual(len(run(6, 0, 5)), 1)                           # exactly 5 completed candles before the confirming one: allowed
        self.assertEqual(run(5, 0, 4), [])                               # 4 before it: below the minimum, no daily cluster
        # the average is over the candles that exist before the confirming one, not divided by 30; the confirming candle
        # (index 7) is not counted even when it is wide
        d = daily(8, {0: 1000, 7: 995})
        d[3]["low"] = d[3]["high"] - 180                                 # one wide candle: ranges 6*100 + 180 over 7
        d[7]["low"] = d[7]["high"] - 5000                                # the confirming candle: ignored
        c = [x for x in eh(chart(FILL), "5m", {"D": d}, tick=0.25) if x["group"] == "D"]
        self.assertAlmostEqual(0.1 * (600 + 180) / 7, 11.142857, places=5)
        self.assertEqual(c[0]["tolerance"], 12.0)                        # 11.14 rounded up to the next whole point

    def test_weekly_group_uses_the_last_12_candles(self):
        def run(i, j):
            w = [dict(time=ts(10) - (31 - k) * 7 * 86400, high=5000 + k * 500, low=4000 + k * 500) for k in range(31)]
            w[i]["high"], w[j]["high"] = 7777, 7772          # weekly tolerance: 10% of range 1000 = 100
            return [x for x in eh(chart(FILL), "5m", {"W": w}, tick=0.25) if x["group"] == "W"]
        self.assertEqual([(x["price"], len(x["members"])) for x in run(18, 29)], [(7777, 2)])    # 18 is the 12th last completed when 29 completes
        self.assertEqual(run(17, 29), [])                                                       # 17 is the 13th

    def test_session_group_uses_5_percent_of_the_average_daily_range(self):
        d = daily(35)                                                     # daily range 100 -> session tolerance 5.0 (the daily 10% would be 10.0)
        def run(h2):
            bars = []
            for day, high in ((19, 200), (20, h2)):                       # NY AM 09:30-12:00 on two days, 15m bars
                for k in range(10):
                    t = ts(9, 30, day) + k * 900
                    bars.append((t, high if k == 4 else high - 20, 100 if k == 5 else 150, high - 10))
            cs = [(t, o, hi, lo, c) for (t, hi, lo, o), c in zip([(b[0], b[1], b[2], b[3]) for b in bars], [0] * len(bars))]
            return [x for x in eh(cs, "15m", {"D": d}, tick=0.25) if x["group"] == "sess"]
        got = run(195)                                                    # 5.0 apart: inside
        self.assertEqual([(x["side"], x["price"], x["label"]) for x in got], [("high", 200, "equal highs")])
        self.assertEqual(got[0]["exists_from"], ts(12, 0, 20))
        self.assertEqual([m["price"] for m in got[0]["members"]], [200, 195])
        self.assertEqual(run(194.75), [])                                 # 5.25 apart: outside (and inside the daily 10%)
        self.assertEqual(run(192.5), [])                                  # 7.5 apart would pass with 10%

    def test_session_group_uses_the_six_back_to_back_windows(self):
        d = daily(35)
        bars = []
        for day, high in ((19, 200), (20, 195)):                          # NY Lunch 12:00-13:30 on two days, 15m bars
            for k in range(6):
                bars.append((ts(12, 0, day) + k * 900, high if k == 2 else high - 20, 100 if k == 3 else 150, high - 10))
        cs = [(t, o, hi, lo, o) for (t, hi, lo, o) in bars]
        got = [x for x in eh(cs, "15m", {"D": d}, tick=0.25) if x["group"] == "sess"]
        self.assertEqual([(x["price"], x["exists_from"]) for x in got], [(200, ts(13, 30, 20))])
        self.assertEqual([m["tag"] for m in got[0]["members"]], ["NY Lunch High Oct-19", "NY Lunch High Oct-20"])

    def test_session_members_are_not_mixed_with_other_groups(self):
        d = daily(35, {30: 200})                                          # a daily high equal to the session high
        bars = [(ts(9, 30) + k * 900, 100, 90, 95) for k in range(10)]
        bars[3] = (bars[3][0], 200, 90, 95)
        cs = [(t, o, h, l, o) for (t, h, l, o) in bars]
        c = eh(cs, "15m", {"D": d}, tick=0.25)
        self.assertEqual(c, [])


def weekly(n, last_end=None, rng=1000):
    """n completed weekly candles with an end, highs 5000 + 500 k (so no two are close), range `rng`."""
    last_end = last_end if last_end is not None else ts(10)
    out = []
    for k in range(n):
        end = last_end - (n - 1 - k) * 7 * 86400
        out.append(dict(time=end - 7 * 86400, high=5000 + 500 * k, low=5000 + 500 * k - rng, end=end))
    return out


def monthly(ranges, last_end=None):
    """completed monthly candles (30 days) with the given ranges, highs 20000 + 1000 k."""
    last_end = last_end if last_end is not None else ts(10)
    n = len(ranges)
    out = []
    for k, r in enumerate(ranges):
        end = last_end - (n - 1 - k) * 30 * 86400
        out.append(dict(time=end - 30 * 86400, high=20000 + 1000 * k, low=20000 + 1000 * k - r, end=end))
    return out


def setp(c, **highs):
    """set candle highs by index name (i<k>=price), keeping each candle's range."""
    for key, h in highs.items():
        x = c[int(key[1:])]
        x["low"] = h - (x["high"] - x["low"])
        x["high"] = h
    return c


def grp(c, g):
    return [x for x in c if x["group"] == g]


class DailyWeeklyMonthlyExpiry(unittest.TestCase):
    """Trader's choice: a D/W/M cluster stays live only while at least two members are inside the last 20/12/3 candles."""

    def test_daily_cluster_expires_when_the_second_newest_member_leaves_the_last_20(self):
        d = daily(35, {10: 3000, 13: 2995})                               # older member: index 10 -> leaves the last 20 when candle 30 completes
        self.assertEqual(grp(eh(chart(FILL), "5m", {"D": d}, tick=0.25), "D"), [])    # expired unswept: not returned
        c = grp(eh(chart(FILL), "5m", {"D": d[:30]}, tick=0.25), "D")                 # candle 30 not in the data yet: still live
        self.assertEqual((len(c), c[0]["price"], c[0]["expires"], c[0]["state"]), (1, 3000, None, "resting"))

    def test_daily_cluster_not_yet_expired_has_no_expiry_time_in_the_data(self):
        d = daily(35, {20: 3000, 25: 2995})                               # candle 40 would be needed: not in the data
        c = grp(eh(chart(FILL), "5m", {"D": d}, tick=0.25), "D")
        self.assertEqual((c[0]["expires"], c[0]["state"]), (None, "resting"))

    def test_daily_second_member_must_be_inside_the_last_20_when_it_forms(self):
        ok = grp(eh(chart(FILL), "5m", {"D": daily(35, {10: 3000, 29: 2995})[:30]}, tick=0.25), "D")   # 29 completes before 10 leaves
        self.assertEqual(len(ok), 1)
        late = grp(eh(chart(FILL), "5m", {"D": daily(35, {10: 3000, 30: 2995})[:31]}, tick=0.25), "D")  # 30 completes as 10 leaves
        self.assertEqual(late, [])

    def test_daily_three_members_expire_with_the_second_newest(self):
        d = daily(40, {10: 3000, 15: 2998, 20: 2995})                    # members 10, 15, 20: 15 is second newest -> leaves at candle 35
        c = grp(eh(chart(FILL), "5m", {"D": d}, tick=0.25), "D")
        self.assertEqual([x for x in c if len(x["members"]) == 3], [])      # expired unswept at candle 35: not returned
        c = grp(eh(chart(FILL), "5m", {"D": d}, tick=0.25, prior_bars=[(d[30]["end"] - 300, 100, 90), (d[30]["end"], 3001, 2000)]), "D")
        top = [x for x in c if len(x["members"]) == 3]                     # swept before the expiry: kept, with its expiry time
        self.assertEqual((len(top), top[0]["expires"], top[0]["state"]), (1, d[35]["end"], "swept"))

    def test_daily_sweep_before_expiry_counts_after_expiry_does_not(self):
        d = daily(35, {10: 3000, 13: 2995})
        exp = d[30]["end"]
        before = [(exp - 7200, 100, 90), (exp - 3600, 3001, 2000)]                              # trades above 3000 after the cluster exists, before expiry
        c = grp(eh(chart(FILL), "5m", {"D": d}, tick=0.25, prior_bars=before), "D")[0]
        self.assertEqual((c["state"], c["swept_time"]), ("swept", exp - 3600))
        after = [(exp + 3600, 3001, 2000)]
        self.assertEqual(grp(eh(chart(FILL), "5m", {"D": d}, tick=0.25, prior_bars=after), "D"), [])   # expired first: dropped

    def test_weekly_cluster_expires_after_12_candles(self):
        w = setp(weekly(31), i10=7777, i14=7772)                         # tolerance 100; 10 leaves the last 12 when candle 22 completes
        self.assertEqual(grp(eh(chart(FILL), "5m", {"W": w}, tick=0.25), "W"), [])                  # expired unswept: not returned
        c = grp(eh(chart(FILL), "5m", {"W": w[:22]}, tick=0.25), "W")                               # candle 22 not in the data: live
        self.assertEqual((len(c), c[0]["expires"], c[0]["state"]), (1, None, "resting"))
        w = setp(weekly(31), i20=7777, i24=7772)                         # leaves when candle 32 completes: not in the data
        c = grp(eh(chart(FILL), "5m", {"W": w}, tick=0.25), "W")
        self.assertEqual((c[0]["expires"], c[0]["state"]), (None, "resting"))

    def test_monthly_cluster_expires_after_3_candles(self):
        m = setp(monthly([1000] * 10), i4=7777, i6=7772)                 # 4 leaves the last 3 when candle 7 completes
        self.assertEqual(grp(eh(chart(FILL), "5m", {"M": m}, tick=0.25), "M"), [])                 # expired unswept: not returned
        c = grp(eh(chart(FILL), "5m", {"M": m[:7]}, tick=0.25), "M")                                # candle 7 not in the data: live
        self.assertEqual((len(c), c[0]["price"], c[0]["expires"], c[0]["state"]), (1, 7777, None, "resting"))
        m = setp(monthly([1000] * 10), i7=7777, i9=7772)                 # 7 would leave when candle 10 completes: not in the data
        c = grp(eh(chart(FILL), "5m", {"M": m}, tick=0.25), "M")
        self.assertEqual((c[0]["expires"], c[0]["state"]), (None, "resting"))
        m = setp(monthly([1000] * 10), i4=7777, i7=7772)                 # 4 is already outside the last 3 when 7 completes
        self.assertEqual(grp(eh(chart(FILL), "5m", {"M": m}, tick=0.25), "M"), [])

    def test_session_clusters_never_expire(self):
        d = daily(35)
        bars = []
        for day, high in ((19, 200), (20, 195)):                         # two NY AM sessions 5 apart (tolerance 5.0)
            for k in range(10):
                bars.append((ts(9, 30, day) + k * 900, high if k == 4 else high - 20, 100 if k == 5 else 150, high - 10))
        bars.append((ts(9, 30, 19) + 90 * 86400, 120, 110, 115))          # data runs on 90 days; nothing trades above 200
        cs = [(t, o, hi, lo, o) for (t, hi, lo, o) in bars]
        c = [x for x in eh(cs, "15m", {"D": d}, tick=0.25) if x["group"] == "sess" and x["price"] == 200]
        self.assertEqual(len(c), 1)
        self.assertEqual((c[0]["expires"], c[0]["state"]), (None, "resting"))

        self.assertIsNone(c[0]["tag"])                                    # the cluster itself is untagged (trader's choice)
        self.assertEqual([m["tag"] for m in c[0]["members"]], ["NY AM High Oct-19", "NY AM High Oct-20"])

class ToleranceWindow(unittest.TestCase):
    """Trader's choice: monthly uses the last 6 monthly candles; others average what exists (up to 30), minimum 5."""

    def run_m(self, ranges, gap):
        n = len(ranges)
        m = setp(monthly(ranges), **{"i%d" % (n - 3): 7777, "i%d" % (n - 1): 7777 - gap})
        return grp(eh(chart(FILL), "5m", {"M": m}, tick=0.25), "M")

    def test_monthly_tolerance_is_10_percent_of_the_last_6_monthly_candles(self):
        ranges = [5000] * 4 + [1000] * 6 + [5000]                        # the last 6 before the confirming candle average 1000 -> 100
        c = self.run_m(ranges, 100)
        self.assertEqual([(x["price"], x["tolerance"]) for x in c], [(7777, 100.0)])
        self.assertEqual(self.run_m(ranges, 100.25), [])

    def test_monthly_needs_6_completed_candles(self):
        self.assertEqual(len(self.run_m([1000] * 7, 50)), 1)              # 6 before the confirming candle
        self.assertEqual(self.run_m([1000] * 6, 50), [])                  # the monthly group has no fallback below 6

    def test_monthly_tolerance_uses_only_the_last_6_even_with_30_or_more(self):
        c = self.run_m([9000] * 30 + [1000] * 6 + [9000], 100)
        self.assertEqual([x["tolerance"] for x in c], [100.0])

    def test_weekly_with_fewer_than_30_averages_the_ones_that_exist(self):
        w = setp(weekly(12), i8=7777, i10=7777 - 100)                  # tolerance 10% of range 1000 = 100 (not diluted by 30)
        c = grp(eh(chart(FILL), "5m", {"W": w}, tick=0.25), "W")
        self.assertEqual([(x["price"], x["tolerance"]) for x in c], [(7777, 100.0)])

    def test_weekly_minimum_5(self):
        def run(n):
            w = setp(weekly(n), **{"i%d" % (n - 3): 7777, "i%d" % (n - 1): 7772})
            return grp(eh(chart(FILL), "5m", {"W": w}, tick=0.25), "W")
        self.assertEqual(len(run(6)), 1)                                  # 5 before the confirming candle
        self.assertEqual(run(5), [])

    def test_30_candles_are_still_the_cap_for_other_groups(self):
        d = daily(40, {36: 3000, 39: 2995})
        for i in range(9):                                               # the oldest 9 candles are wide; the 30 before the confirming candle (9..38) count
            d[i]["low"] = d[i]["high"] - 1000
        c = grp(eh(chart(FILL), "5m", {"D": d}, tick=0.25), "D")
        self.assertEqual([x["tolerance"] for x in c if x["price"] == 3000], [10.0])

    def test_session_group_falls_back_the_same_way(self):
        def run(n):
            d = daily(n)                                                 # range 100 -> 5% = 5.0
            bars = []
            for day, high in ((19, 200), (20, 195)):
                for k in range(10):
                    bars.append((ts(9, 30, day) + k * 900, high if k == 4 else high - 20, 100 if k == 5 else 150, high - 10))
            cs = [(t, o, hi, lo, o) for (t, hi, lo, o) in bars]
            return [x for x in eh(cs, "15m", {"D": d}, tick=0.25) if x["group"] == "sess"]
        got = run(5)
        self.assertEqual([(x["price"], x["tolerance"]) for x in got], [(200, 5.0)])
        self.assertEqual(run(4), [])                                     # fewer than 5 completed daily candles: no session cluster

    def test_session_cluster_uses_the_rounded_up_tolerance(self):
        def run(rng):
            d = daily(35)
            for c in d:
                c["low"] = c["high"] - rng
            bars = []
            for day, high in ((19, 200), (20, 195)):                     # 5 apart
                for k in range(10):
                    bars.append((ts(9, 30, day) + k * 900, high if k == 4 else high - 20, 100 if k == 5 else 150, high - 10))
            cs = [(t, o, hi, lo, o) for (t, hi, lo, o) in bars]
            return [x for x in eh(cs, "15m", {"D": d}, tick=0.25) if x["group"] == "sess"]
        got = run(90)                                                    # 5% of 90 = 4.5 -> 5.0: the pair clusters
        self.assertEqual([(x["price"], x["tolerance"]) for x in got], [(200, 5.0)])
        self.assertEqual(run(80), [])                                    # 5% of 80 = 4.0 stays 4.0: 5 apart is outside

    def test_known_limitation_daily_weekly_monthly_charts_raise(self):
        for tf in ("D", "W", "M", "1d"):
            with self.assertRaises(ValueError):
                eh(chart(FILL), tf, {})


if __name__ == "__main__":
    unittest.main()
