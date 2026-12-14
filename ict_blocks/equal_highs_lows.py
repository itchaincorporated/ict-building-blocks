"""Equal highs and lows (relative equal highs/lows) clusters, per the definition page (daily/weekly/monthly expiry, tolerance fallback, known limitation; see the end of the list below).

Definition (see definitions/equal-highs-lows.md). Highs are written out; lows are the mirror.
  Members:    unswept levels, grouped by the timeframe they come from. Groups: the chart's own swing group (confirmed
              swings, see swing_points.py, within the last 120 candles of that timeframe); the 1h swing group when the
              chart is below 1h; the 4h swing group when the chart is below daily (a 4h chart does not add a second 4h
              group); the daily (last 20), weekly (last 12) and monthly (last 3) completed CME-session candle highs/lows;
              and the high/low of each completed session (the six back-to-back windows of liquidity.md, ET: Asia
              18:00-02:00, London 02:00-08:00, NY Pre 08:00-09:30, NY AM 09:30-12:00, NY Lunch 12:00-13:30, NY PM
              13:30-17:00; start inclusive, end exclusive).
  Same group:  a cluster forms only between members of the same group. There are no mixed clusters.
  Sweep:      a trade strictly beyond a level (high > level for highs, low < level for lows) on the chart timeframe,
              after the level became a level, sweeps it. The candle may close beyond or back inside, and it does not
              need to have closed: only time, high and low are ever read. The first sweep, in ETH or RTH, consumes it.
              A swept member no longer counts.
  Tolerance:  10% of the average range (high - low) of the last 30 completed candles of the group's own timeframe,
              ending with the candle before the one that confirms the last member (the confirming candle and the live
              candle are not included), measured when the cluster completes. The result is rounded up to the next whole
              point. Sessions use 5% of the average range of the last 30 daily candles, rounded up the same way. Fewer than 30 completed candles: the monthly group uses the last
              6 monthly candles (and needs 6); every other group (sessions included) averages the completed candles it
              has (in the shortened window), up to 30, and needs at least 5; below that minimum the group forms no cluster.
  Clustering: members sorted from the most extreme price downward; a cluster is a run of members within the tolerance
              of its most extreme member; it needs at least two different candles; when the grouping can be split more
              than one way, overlapping clusters are all valid; the level is the highest member (lowest for lows).
  Expiry:     a swing cluster stays live only while at least two of its members are within the last 120 candles of
              their timeframe; a daily, weekly or monthly cluster only while at least two of its members are within the
              last 20 daily, 12 weekly or 3 monthly candles (the second-newest member aging out expires it). Session
              clusters never expire: they stay live until swept.
              An expired cluster is no longer liquidity and is no longer tracked: it is not returned.
  Immediate sweep: a cluster swept by the very first bar after it completes never rests as liquidity and is not reported.
  Output:     per cluster: price (level), side, group/timeframe, member wicks, swept state, exists-from time, expiry.
Not part of the definition: which cluster to trade, round numbers, trendlines, draw on liquidity.

DISCRETIONARY PARAMETERS. The constants below (120, 30, the monthly 6, the minimum 5, 10%, 5%, the round-up to the next whole point, 20/12/3, the session
windows, and "the first sweep in ETH or RTH consumes a level") are the trader's discretionary choices. They are not ICT
recommendations.

KNOWN LIMITATION. The chart (execution) timeframe must be intraday, 1m up to 4h. Daily, weekly and monthly charts are not
supported and raise ValueError: the page does not say what their groups would be (the daily group would duplicate the
chart's own swing group). Execution is on the intraday timeframe. Trader's choice: fine for now, state it as a known
limitation.

Trader's choices:
  - Daily, weekly and monthly clusters expire like swing clusters: live only while at least two members are inside the last
    20 daily, 12 weekly or 3 monthly candles. Session clusters never expire (live until swept). Swing clusters keep the
    rule "at least two members within the last 120 candles".
  - Tolerance window: the monthly group uses the last 6 completed monthly candles instead of 30. Every other group with
    fewer than 30 completed candles averages whatever completed candles exist, up to 30, with a minimum of 5 (below 5 no
    clusters for that group). The session rule (5% of the daily average) takes the same fallback and minimum.
  - Tolerance (choice 11: the candle window ENDS ONE CANDLE BEFORE the candle that
    confirms the last member (the confirming candle is not included; up to 30 candles before it, monthly 6, the fewer-than-30
    fallback and the minimum 5 apply to the candles in that shortened window). The tolerance (10% of the average range;
    sessions 5% of the average daily range) is rounded UP TO THE NEXT WHOLE POINT (ceil; a value within 1e-9 above an
    integer stays on that integer). It applies to sessions too. The tolerance is now at least 1 point (0 only when the
    average range is 0).
  - Choice 9 confirmed: only ended sessions count as levels, not live sessions.
  - Partial 1h/4h buckets are dropped (unchanged). Daily/weekly/monthly charts stay unsupported (known limitation).
  - there is no 'expired' state. Expired levels and clusters are not tracked: a level
    that ages out of its lookback without being swept is dropped from every output (full history included), and a level
    swept at or after its expiry (it expired first) is dropped too. A level swept before its expiry stays swept.
    Only two states exist: 'resting' and 'swept'.
  - (liquidity.py) A 1m execution timeframe uses both order-flow options of the alignment table (4h and 1h); each level
    says which order-flow timeframe it came from.
Interpretation choices 1 to 4 and 7 below are the trader's choices.

Interpretation choices (the page is silent or ambiguous; most literal reading taken). 1-4, 7, 8, 9, 11 and 12 are
the trader's choices; the others are implementation choices:
  1. Overlapping clusters: for every member taken as the most extreme one, the run within tolerance is a candidate;
     only maximal runs are kept (a run contained in a larger run is dropped). 100, 99, 98 (tolerance 3) is one cluster
     of three; 100, 98, 96 (tolerance 3) is two clusters {100, 98} and {98, 96}.
  2. A cluster "completes" each time one of its members is confirmed. When a later member joins an existing cluster,
     the larger cluster replaces the smaller one (its exists-from time is the later one, its tolerance is re-measured
     then). A smaller cluster contained in a larger one at the same time is not reported separately.
  3. A swing is known (member) once its confirming candle has COMPLETED (open + candle length), the same moment
     the swing's confirmed_index candle is over; a candle-based level exists once its candle has completed (as in
     order_block_2016.py). A sweep can only come from candles opening at or after that moment.
  4. "Last 120 candles": at time T the current candle is the last candle of the timeframe that opened at or before T and
     it counts, so a swing at index i is a member while the current index is <= i + 119. The expiry time is the open
     time of candle i + 120 (None when that candle is not in the data yet).
  5. For a daily/weekly/monthly cluster, "inside the last 20/12/3 candles" follows the
     candle levels of liquidity.py: member candle k is inside until candle k + 20/12/3 has completed, so the expiry time
     is the END of candle k + N (the second-newest member's). Members must also be inside the window when the cluster
     forms. None when candle k + N is not in the `htf` list.
  6. The tolerance averages the last 30 completed candles, or the last 6 for the monthly
     group, measured at the moment the cluster completes. Fewer than 30 (non-monthly): the average of the completed
     candles that exist, with at least 5. The monthly group has no fallback: it needs 6 completed monthly candles (the
     literal reading of "monthly uses 6; every other group falls back").
  7. Identity of "different candles": the source candle of the member (swing candle, daily/weekly/monthly candle, or
     session). Two members never share a wick inside one group under these rules, so the "same wick from two
     sources counts once" rule only dedupes identical identities.
  8. 1h and 4h swing groups are built from the chart bars (and `prior_bars`) when the caller does not pass a series.
     4h candles are anchored at 18:00 ET (the CME session open: 18, 22, 02, 06, 10, 14 ET), 1h candles on the hour. A
     bucket that the data covers only partly at its start, or that has not finished by the end of the data, is dropped.
  9. A session counts only when its window has ended by the end of the data, it has at least one bar inside the
     window, and the data covers the window (the first bar of the data is at or before the window start), so
     partly-covered sessions at the start of the data are dropped. An empty first minute does not drop a session
     the data covers.
 11. The candles of the tolerance include the confirming candle itself (it has completed at that moment). Measured one
     candle earlier, a borderline pair can fall on the other side of the tolerance.
 12. (Trader's choice.) A cluster that is swept by the very first bar after it completes never rests as
     liquidity, so it is NOT reported: it is dropped from every output (the full list and the as-of lists). "The very
     first bar" is the first bar opening at or after the cluster's exists-from time; a cluster whose sweep time is
     that bar's open is dropped. A cluster that rests for at least one bar and is swept later stays, as swept. The
     members' own sweep state is unchanged.
 13. A cluster's swept state is computed from its own level price, from the moment it exists (its members' sweeps are
     separate). A sweep that happens at or after the expiry is not recorded; the cluster had expired first and is not returned.
 Session tag (trader's choice): every session level carries `tag` = "<Session> <High|Low> <Mon>-<DD>" (e.g. "London
 High Oct-21", "Asia Low Oct-20"; month as the English 3-letter abbreviation, day two digits, date = the ET date the
 session starts on, so for Asia the evening of its 18:00 open). Session cluster members carry the same tag. Swing,
 candle and cluster levels have `tag` None.
 (The numbers are kept from the earlier list; 10, daily/weekly/monthly charts, is now the known limitation above.)

Candles are (time, open, high, low, close) with `time` the candle's open time in unix seconds UTC. `htf` maps
'M', 'W', 'D' to lists of dicts with `time` (open), `high`, `low` and an optional `end`, as in order_block_2016.py
(the CME-session candles; the last one may be forming and is then not used). `prior_bars` (optional,
(time, high, low), ascending, before `candles`) are earlier, same-or-coarser bars: they are used for sweep checks,
session highs/lows and the 1h/4h series. `series` (optional) maps '1h' / '4h' to ready-made candles
(time, open, high, low, close) to use instead of aggregating. `tick` (e.g. 0.25) compares prices on the tick grid.
"""
from __future__ import annotations
import bisect
import math
import datetime as _dt
from . import order_block_2016 as N
from .order_block_2016 import ET, is_eth
from .swing_points import swing_highs, swing_lows

# ---- the trader's discretionary choices (not ICT rules) ----
SWING_CAP = 120                  # swings count while within the last 120 candles of their timeframe
TOL_WINDOW = 30                  # the tolerance uses the last 30 completed candles
TOL_WINDOW_MONTHLY = 6           # ... except the monthly group: the last 6 completed monthly candles
TOL_MIN = 5                      # fewer than 30 available: average what exists, but at least 5 candles (not for monthly)
TOL_FRACTION = 0.10              # 10% of the average (high - low) range
SESSION_TOL_FRACTION = 0.05      # sessions: 5% of the average daily range
LOOKBACK = N.LOOKBACK            # {"M": 3, "W": 12, "D": 20} completed candles (order_block_2016.py)
SESSIONS = {                     # ET windows (start h, m, end h, m), start inclusive, end exclusive; an end past 24:00
    "Asia": (18, 0, 26, 0),      # runs into the next day (Asia 18:00 to 02:00); keyed to the date of the start
    "London": (2, 0, 8, 0),
    "NY Pre": (8, 0, 9, 30),
    "NY AM": (9, 30, 12, 0),
    "NY Lunch": (12, 0, 13, 30),
    "NY PM": (13, 30, 17, 0),
}                                # back to back, 17:00 to 18:00 is the CME maintenance break
# -------------------------------------------------------------
TF_SECONDS = {"1m": 60, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400}
EPS = 1e-9
ROUND_EPS = 1e-9                 # float noise allowed before rounding the tolerance up (2.0000000001 stays 2)


def _k(p, tick):
    return N._k(p, tick)


# ---------------------------------------------------------------- series ------

def _bucket_start(t, minutes):
    """Open time of the `minutes`-long candle containing t, candles anchored at 18:00 ET (wall clock)."""
    d = _dt.datetime.fromtimestamp(t, ET).replace(second=0, microsecond=0)
    back = ((d.hour * 60 + d.minute - 18 * 60) % 1440) % minutes
    return int((d - _dt.timedelta(minutes=back)).timestamp())


def aggregate(bars, minutes, data_end):
    """(time, high, low) bars -> candles dict(time, high, low, end) of `minutes`, anchored at 18:00 ET. The first
    bucket is dropped when its first bar does not open at the bucket start; buckets that end after `data_end`
    are dropped."""
    out = []
    first_bar = None
    for t, h, l in bars:
        s = _bucket_start(t, minutes)
        if out and out[-1]["time"] == s:
            c = out[-1]
            c["high"] = max(c["high"], h)
            c["low"] = min(c["low"], l)
        else:
            out.append(dict(time=s, high=h, low=l, end=s + minutes * 60))
            if first_bar is None:
                first_bar = t
    if out and first_bar != out[0]["time"]:
        out.pop(0)
    return [c for c in out if c["end"] <= data_end]


def _chart_series(cs, tf):
    sec = TF_SECONDS[tf]
    return [dict(time=c[0], high=c[2], low=c[3], end=c[0] + sec) for c in cs]


def _htf_series(lst):
    ends = N._ends(lst)
    return [dict(time=c["time"], high=c["high"], low=c["low"], end=e) for c, e in zip(lst, ends) if e is not None]


def groups_for(tf):
    """Swing groups and fixed groups a chart of timeframe `tf` uses (page section 3)."""
    sec = TF_SECONDS[tf]
    g = [tf]
    if sec < 3600:
        g.append("1h")
    if sec < 86400 and tf != "4h":
        g.append("4h")
    return g + ["D", "W", "M", "sess"]


class Ctx:
    """The numbers every builder needs, from time, high and low only."""

    def __init__(self, candles, tf, htf, tick=None, prior_bars=(), series=None, as_of=None):
        if tf not in TF_SECONDS:
            raise ValueError("chart timeframe must be one of %s (known limitation: daily, weekly and monthly charts are "
                             "not supported; execution is intraday)" % list(TF_SECONDS))
        self.tf, self.htf, self.tick, self.series = tf, htf or {}, tick, series or {}
        self.cs = [tuple(c[:5]) for c in candles]
        self.bars = [(b[0], b[1], b[2]) for b in prior_bars] + [(c[0], c[2], c[3]) for c in self.cs]
        if as_of is not None:                           # as-of: only bars opening before t; data end is t
            self.cs = [c for c in self.cs if c[0] < as_of]
            self.bars = [b for b in self.bars if b[0] < as_of]
        self.times = [b[0] for b in self.bars]
        self.hk = [_k(b[1], tick) for b in self.bars]
        self.lk = [_k(b[2], tick) for b in self.bars]
        self.data_end = as_of if as_of is not None else ((self.cs[-1][0] + TF_SECONDS[tf]) if self.cs else 0)
        self._series = {}

    def first_beyond(self, start, side, price):
        """Index into bars of the first bar opening at or after `start` whose high (low) is strictly beyond price."""
        p = _k(price, self.tick)
        arr = self.hk if side == "high" else self.lk
        for i in range(bisect.bisect_left(self.times, start), len(arr)):
            if (arr[i] > p) if side == "high" else (arr[i] < p):
                return i
        return None

    def timeframe_series(self, tf):
        """Candles dict(time, high, low, end) of timeframe tf: the chart's own, a caller series, M/W/D from `htf`,
        or aggregated from the bars."""
        if tf in self._series:
            return self._series[tf]
        if tf == self.tf:
            s = _chart_series(self.cs, tf)
        elif tf in self.series:
            sec = TF_SECONDS[tf]
            s = [dict(time=c[0], high=c[2], low=c[3], end=c[0] + sec) for c in self.series[tf]]
        elif tf in LOOKBACK:
            s = _htf_series(self.htf.get(tf, []))
        elif tf in TF_SECONDS and TF_SECONDS[tf] >= TF_SECONDS[self.tf]:
            s = aggregate(self.bars, TF_SECONDS[tf] // 60, self.data_end)
        else:
            raise ValueError("cannot build %s candles from a %s chart" % (tf, self.tf))
        s = [c for c in s if c["end"] <= self.data_end]
        self._series[tf] = s
        return s


# ---------------------------------------------------------------- levels ------

def _level(ctx, side, price, group, source, label, time, ident, exists_from, expires):
    i = ctx.first_beyond(exists_from, side, price)
    return dict(side=side, price=price, group=group, source=source, label=label, time=time, ident=ident,
                exists_from=exists_from, expires=expires, tag=None,
                raw_sweep=ctx.bars[i][0] if i is not None else None)


def swing_levels(ctx, tf, source="swing"):
    """Confirmed swing highs/lows of timeframe tf as levels: exist once the confirming candle has completed, live
    while within the last SWING_CAP candles (expires at the open of candle index + SWING_CAP)."""
    ser = ctx.timeframe_series(tf)
    ch = [(c["time"], c["high"], c["low"]) for c in ser]
    out = []
    for side, lst in (("high", swing_highs(ch, ctx.tick)), ("low", swing_lows(ch, ctx.tick))):
        for s in lst:
            e = s["index"] + SWING_CAP
            out.append(_level(ctx, side, s["price"], tf, source, "%s swing" % tf, s["time"], (tf, s["time"]),
                              ser[s["confirmed_index"]]["end"], ser[e]["time"] if e < len(ser) else None))
    return out


def candle_levels(ctx, source="htf"):
    """Highs/lows of completed M/W/D candles: exist from the candle's end, live while in the last 3/12/20."""
    out = []
    for g, n in LOOKBACK.items():
        lst = ctx.htf.get(g)
        if not lst:
            continue
        ends = N._ends(lst)
        for k, c in enumerate(lst):
            if ends[k] is None or ends[k] > ctx.data_end:
                continue
            exp = ends[k + n] if k + n < len(lst) else None
            for side in ("high", "low"):
                out.append(_level(ctx, side, c[side], g, source, g, c["time"], (g, c["time"]), ends[k], exp))
    return out


MONTH_ABBR = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def session_tag(name, side, date):
    """Tag of a session level (trader's choice): "<Session> <High|Low> <Mon>-<DD>", e.g. "London High Oct-21".
    `date` is the ET calendar date on which the session starts (for Asia, 18:00-02:00 ET, the evening of its 18:00 open)."""
    return "%s %s %s-%02d" % (name, "High" if side == "high" else "Low", MONTH_ABBR[date.month - 1], date.day)


def session_levels(ctx, source="session"):
    """High/low of each completed session; exist from the window end; no expiry."""
    out = []
    if not ctx.bars:
        return out
    d0 = _dt.datetime.fromtimestamp(ctx.bars[0][0], ET).date() - _dt.timedelta(days=1)
    d1 = _dt.datetime.fromtimestamp(ctx.bars[-1][0], ET).date()
    d = d0
    while d <= d1:
        for name, (h1, m1, h2, m2) in SESSIONS.items():
            a = int(_dt.datetime(d.year, d.month, d.day, h1, m1, tzinfo=ET).timestamp())
            e = int((_dt.datetime(d.year, d.month, d.day, tzinfo=ET) + _dt.timedelta(hours=h2, minutes=m2)).timestamp())
            if e > ctx.data_end:
                continue
            i, j = bisect.bisect_left(ctx.times, a), bisect.bisect_left(ctx.times, e)
            if j - i < 1:
                continue
            if ctx.times[0] > a:
                continue                                    # window start not covered: partial at the start of the data
            seg = ctx.bars[i:j]
            hi, lo = max(b[1] for b in seg), min(b[2] for b in seg)
            ident = (name, d.isoformat())
            wt = lambda idx, key: next(b[0] for b in seg if b[idx] == key)
            for side, price, idx in (("high", hi, 1), ("low", lo, 2)):
                lv = _level(ctx, side, price, "sess", source, name, wt(idx, price), ident, e, None)
                lv["tag"] = session_tag(name, side, d)
                out.append(lv)
        d += _dt.timedelta(days=1)
    return out


def base_levels(ctx, groups=None):
    """Every candidate member of the requested groups (default: all groups the chart uses), as levels."""
    want = groups or groups_for(ctx.tf)
    out = []
    for g in want:
        if g == "sess":
            out += session_levels(ctx)
        elif g in LOOKBACK:
            out += [l for l in candle_levels(ctx) if l["group"] == g]
        else:
            out += swing_levels(ctx, g)
    return out


def finish(ctx, lv):
    """Add the sweep record and the state ('resting' or 'swept'). A sweep at or after the expiry is not a sweep of a
    live level: the level had already expired, so it has no sweep. Whether such a level is still tracked is decided
    by `aged_out` (it is not): finish itself only records the sweep."""
    sw = lv["raw_sweep"]
    if sw is not None and lv["expires"] is not None and sw >= lv["expires"]:
        sw = None
    lv["swept_time"] = sw
    lv["sweeps"] = [dict(time=sw, session="ETH" if is_eth(sw) else "RTH")] if sw is not None else []
    lv["state"] = "swept" if sw is not None else "resting"
    return lv


def aged_out(ctx, lv):
    """True when a finished level expired (its expiry is inside the data) before being swept. Such a level is no longer
    liquidity and is not tracked (trader's choice): it is dropped from every output. A level swept before its expiry
    is kept as swept; a level swept at or after its expiry expired first, so it is dropped as well."""
    return lv["swept_time"] is None and lv["expires"] is not None and lv["expires"] <= ctx.data_end


def swept_at_once(ctx, lv):
    """True when a level is swept by the very first bar opening at or after its exists-from time. For a cluster this
    means it never rests as liquidity, so it is not reported (trader's choice, choice 12)."""
    sw = lv["swept_time"]
    if sw is None:
        return False
    i = bisect.bisect_left(ctx.times, lv["exists_from"])
    return i < len(ctx.times) and ctx.times[i] == sw


# -------------------------------------------------------------- clusters ------

def _tolerance_fn(ctx, group):
    if group == "sess":
        ser, frac = _htf_series(ctx.htf.get("D", [])), SESSION_TOL_FRACTION
    elif group in LOOKBACK:
        ser, frac = _htf_series(ctx.htf.get(group, [])), TOL_FRACTION
    else:
        ser, frac = ctx.timeframe_series(group), TOL_FRACTION
    ends = [c["end"] for c in ser]
    rng = [c["high"] - c["low"] for c in ser]

    window, minimum = (TOL_WINDOW_MONTHLY, TOL_WINDOW_MONTHLY) if group == "M" else (TOL_WINDOW, TOL_MIN)

    def tol(T):
        # Candles that completed STRICTLY BEFORE T: the confirming candle (it completes at T) and the live candle are
        # not included (trader's choice). For sessions (T is not a daily candle end) this is the completed daily candles.
        n = bisect.bisect_left(ends, T)
        if n < minimum:
            return None
        k = min(n, window)
        return float(math.ceil(frac * sum(rng[n - k:n]) / k - ROUND_EPS))   # rounded up to the next whole point
    return tol


def clusters_at(members, side, tol, tick):
    """Maximal runs of members (sorted from the most extreme price down) within `tol` of the run's most extreme
    member. Returns lists of members (most extreme first). Overlapping runs are all returned."""
    ms = sorted(members, key=lambda m: -_k(m["price"], tick) if side == "high" else _k(m["price"], tick))
    lim = tol + EPS
    runs, prev_end = [], -1
    for a in range(len(ms)):
        top = _k(ms[a]["price"], tick)
        e = a
        while e + 1 < len(ms) and abs(top - _k(ms[e + 1]["price"], tick)) * (tick or 1) <= lim:
            e += 1
        if e > prev_end:                  # not contained in the run of an earlier, more extreme member
            runs.append(ms[a:e + 1])
        prev_end = max(prev_end, e)
    return runs


def equal_highs_lows(candles, tf, htf, tick=None, prior_bars=(), series=None, as_of=None):
    """Clusters of equal highs / equal lows for a chart of timeframe `tf` ('1m', '5m', '15m', '30m', '1h', '4h').
    Returns a list of dicts: side, group, price (the level), tolerance, members (dicts with price, time, group,
    ident, swept_time, state), exists_from, expires, swept_time, sweeps, state ('resting'|'swept'),
    plus the keys of a level (source 'equal', label 'equal highs'|'equal lows'). Clusters that expired before being swept
    are not returned. Sorted by exists_from, price. `as_of`, if set, computes strictly from data up to that time
    (bars opening before it; the data end is that time)."""
    ctx = Ctx(candles, tf, htf, tick, prior_bars, series, as_of=as_of)
    done = {}
    for group in groups_for(tf):
        if group == "sess" and "D" not in ctx.htf:
            continue
        tol = _tolerance_fn(ctx, group)
        lv = [finish(ctx, l) for l in base_levels(ctx, [group])]
        for side in ("high", "low"):
            ms = [l for l in lv if l["side"] == side]
            for T in sorted({l["exists_from"] for l in ms}):
                if T > ctx.data_end:
                    continue
                tl = tol(T)
                if tl is None:
                    continue
                live = [l for l in ms if l["exists_from"] <= T and (l["expires"] is None or T < l["expires"])
                        and (l["raw_sweep"] is None or l["raw_sweep"] >= T)]
                seen, uniq = set(), []
                for l in live:                                   # the same wick counts once
                    key = (l["ident"], l["price"])
                    if key not in seen:
                        seen.add(key)
                        uniq.append(l)
                for run in clusters_at(uniq, side, tl, tick):
                    ids = frozenset(m["ident"] for m in run)
                    if len(ids) < 2 or not any(m["exists_from"] == T for m in run):
                        continue
                    kk = (group, side)
                    cur = done.setdefault(kk, [])
                    if any(r["ids"] >= ids for r in cur):
                        continue
                    cur[:] = [r for r in cur if not r["ids"] < ids]
                    cur.append(dict(ids=ids, T=T, tol=tl, run=run))
    out = []
    for (group, side), recs in done.items():
        for r in recs:
            run = r["run"]
            price = max(m["price"] for m in run) if side == "high" else min(m["price"] for m in run)
            exp = None
            if group != "sess":                                  # swing, D, W, M clusters expire; sessions never do
                ex = sorted((m["expires"] if m["expires"] is not None else float("inf") for m in run), reverse=True)
                exp = ex[1] if ex[1] != float("inf") else None   # second-newest member ages out
            lv = _level(ctx, side, price, group, "equal", "equal highs" if side == "high" else "equal lows",
                        min(m["time"] for m in run), r["ids"], r["T"], exp)
            finish(ctx, lv)
            if aged_out(ctx, lv):                                # expired unswept: not tracked, not returned
                continue
            if swept_at_once(ctx, lv):                           # swept by the first bar after it completes: never rested
                continue
            lv["tolerance"] = r["tol"]
            lv["members"] = [dict(price=m["price"], time=m["time"], group=group, ident=m["ident"],
                                  swept_time=m["swept_time"], state=m["state"], tag=m.get("tag"))
                             for m in sorted(run, key=lambda m: -m["price"] if side == "high" else m["price"])]
            out.append(lv)
    out.sort(key=lambda l: (l["exists_from"], l["price"], l["group"]))
    return out
