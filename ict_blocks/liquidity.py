"""Liquidity: the list of resting levels, per the definition page.

Definition (see definitions/liquidity.md). A high is buy-side liquidity, a low is sell-side liquidity.
  Level:    price, side, source, the time it became a level.
  Sources:  1. higher-timeframe candles: every high and low of the last 3 monthly, 12 weekly and 20 daily completed CME
               session candles (as in order_block_2016.py); a level exists once its candle has completed. The last
               completed daily and weekly candle in the set are labelled prior day / prior week.
            2. order-flow swings: every confirmed swing high/low on the order-flow timeframe, within the last 120 candles of
               that timeframe; a swing becomes a level once confirmed. The level comes from the order-flow timeframe, not
               the execution timeframe (pairing: definitions/timeframe-alignment.md). When the table gives the
               execution timeframe more than one order-flow timeframe (1m: 4h and 1h), the levels of ALL of them are
               drawn, each tagged with the order-flow timeframe it came from (`orderflow_tf`).
            3. sessions: high and low of each completed Asia (18:00-02:00 ET), London (02:00-08:00), NY Pre (08:00-09:30),
               NY AM (09:30-12:00), NY Lunch (12:00-13:30) and NY PM (13:30-17:00) session. The six windows are back to
               back, each includes its start minute and ends before its end minute (17:00-18:00 is the CME maintenance
               break); a session level exists once its window has ended.
            4. time cycles: high and low of completed time cycles, with the boundaries of smt_cycle.py (the SMT entry's
               time cycles). A cycle level exists once its cycle has ended; label = cycle length and start time
               ("90m 08:30"). 90m cycles (start 01:00 ET, 16 a day, the 23:30 cycle runs to 01:00): every completed cycle
               of the current CME session and of the session before it (the prior trading day, from its 18:00 open). 4h
               cycles (start 18:00 ET: 18, 22, 02, 06, 10, 14): the two most recent completed. 6h cycles (start 18:00 ET:
               18, 00, 06, 12): the two most recent completed.
            5. equal highs and lows: every live cluster from equal_highs_lows.py as its own level, labelled equal highs
               (buy-side) / equal lows (sell-side); price = highest member (lowest for lows); it exists from when the
               cluster completes and follows the cluster's own expiry. Members stay as their own levels in their source.
  Swept:    a level is swept when price on the execution timeframe trades strictly beyond it after it became a level
            (high > level for highs, low < level for lows). The candle may close beyond or back inside, and it does not
            need to have closed: only time, high and low are read. The first sweep, in ETH or RTH, consumes the level
            and is marked with its session. A cluster is swept when price trades strictly beyond its level, and its
            swept state is kept separately from its members' states.
  List:     every level is reported with its state (resting or swept) and its sweep time. A swept level is kept, not
            deleted. Only unswept levels count as liquidity. Filtering is the same in every source.
Not part of the definition: draw on liquidity, which cluster or level to trade, round numbers, trendlines, orders.

DISCRETIONARY PARAMETERS. The 120-candle swing limit, the session windows, the 3/12/20 candle counts, the time-cycle
lengths (90m, 4h, 6h), how many cycles are kept (the prior day's 90m cycles, the two most recent 4h and 6h cycles) and the
6h boundaries, and "an ETH or an RTH sweep consumes a level" are the trader's discretionary choices. They are not ICT
recommendations. The session windows are not ICT's killzone times.

KNOWN LIMITATION. The execution (chart) timeframe must be intraday, 1m up to 4h. Daily, weekly and monthly execution
charts are not supported and raise ValueError (Trader's choice: execution is on the intraday timeframe; fine for now).

Trader's choices, besides those in equal_highs_lows.py (the clusters' D/W/M expiry, the tolerance fallback):
  - There is no 'expired' state, reversing the earlier choice to keep it): a level that ages out of
    its lookback without being swept has expired, is no longer liquidity and is no longer tracked. It is not in the full
    output nor in the as-of lists. A level swept before its expiry stays swept; one swept at or after its expiry expired
    first and is dropped. Only 'resting' and 'swept' exist.
  - An equal highs/lows cluster swept by the very first bar after it completes never rests as liquidity and is not
    reported (see equal_highs_lows.py, choice 12); it is absent from the full list and from the as-of lists.
  - A 1m execution timeframe uses BOTH order-flow options of the alignment table (4h and 1h): `order_flow_timeframes('1m')`
    returns both, `liquidity()` draws the swing levels of both, and each swing level carries `orderflow_tf`.

Interpretation choices (all trader's choices; the shared ones are listed in equal_highs_lows.py too):
  1. `liquidity()` returns the levels of the data, each with exists_from, expires and the sweep. A level that left its
     lookback (the 3/12/20 candles, the 120 swing candles, or a cluster's expiry) unswept has expired and is NOT
     returned (not tracked); a sweep at or after the expiry is not recorded and the level is dropped likewise. A level
     swept before its expiry is returned as swept. As-of lists are computed strictly from data up to t: pass `as_of=t`
     to `liquidity()`, or call `liquidity_at(candles, t, tf, ...)` (it truncates internally: only bars opening before t,
     and the data end is t even when no bar printed just before t). Then `liquidity_at(data, t, tf, ...)` equals
     `liquidity_at(data truncated to t, t, tf, ...)`. Filtering a list from a longer run with `liquidity_at(levels, t)`
     can miss levels that later expired unswept or equal clusters later replaced by a larger one. `resting_at` is the
     unswept ones of `liquidity_at`. (Confirmed.)
  2. The execution timeframe is the chart timeframe `tf`. Equal highs/lows clusters are those of that chart (which
     groups it uses depends on `tf`), while the order-flow swing source uses the order-flow timeframe(s): by default
     the ones the alignment table gives for `tf`; a caller may still name one (or a list) explicitly. (Confirmed;
     the trader keeps the option to name a different order-flow timeframe: the library is for reference and this may
     change.)
  3. "Members stay in the list as their own levels in their own source": a cluster member that is a daily/weekly/monthly
     candle level, a session level, or a swing of the order-flow timeframe already is a level of its source, so nothing
     is added. A member from a group that is not a liquidity source (the chart's own swings, or the 1h/4h swings when
     the order-flow timeframe is another one) is listed only inside its cluster (`members`), not as a separate level.
     (Confirmed.)
  4. Only the first sweep is recorded (it consumes the level), so `sweeps` has at most one entry. (Confirmed.)
  5. Order-flow timeframe pairing: `order_flow_timeframes(execution)` reads the table of timeframe-alignment.md. 5m maps
     to 4h; 1m maps to both 4h and 1h, so `liquidity()` draws both. `order_flow_timeframe(execution)`
     (singular) returns the one timeframe when the table gives exactly one, and raises for 1m. (Confirmed.)
  6. Only the order-flow swing levels carry `orderflow_tf` (the timeframe the swing was taken from); the other sources
     have `orderflow_tf` None. The same price on the 4h and on the 1h order-flow timeframe gives two levels (one each).
     A cluster of 4h/1h swings (a group of the chart's equal-highs groups) is not tagged: it is not an order-flow level.
     Session levels carry `tag` = "<Session> <High|Low> <Mon>-<DD>", e.g. "London High Oct-21", "NY Lunch Low Oct-22",
     "Asia Low Oct-20" (English 3-letter month, two-digit day, the ET date the session starts on; for Asia 18:00-02:00
     the evening of its 18:00 open). Candle, swing, cycle and cluster levels have `tag` None. (Confirmed with the session
     tag.)
  7. Cycle levels (source 'cycle'): `group` is the cycle length ('90m', '4h', '6h'), `label` is "<length> <HH:MM>" with the
     cycle's start time in ET, `time` is the cycle's start (the level's wick is not recorded), and `orderflow_tf` and
     `tag` are None. Cycles are cut with smt_cycle._cycle (wall-clock ET, so DST days keep the ET boundaries); a cycle
     without bars is skipped, and one whose start the data does not cover (the first bar of the data is after
     the cycle start; the 17:30 90m cycle is covered from the 18:00 open) is dropped, as for sessions. An empty first
     minute does not drop a cycle the data covers. A 90m level lives while its cycle belongs to the current CME session or
     the one before it (sessions are the 18:00-17:00 ET days that have bars, so Monday's prior day is Friday); the
     time it expires is the 18:00 open of the second session after its own. A 4h or 6h level lives while it is one of
     the two most recent completed cycles with bars (it expires when the second cycle after it ends). An expired
     unswept level is dropped like any other source (choice 1). Cycle levels are not members of equal highs/lows
     clusters (that page does not list them).
"""
from __future__ import annotations
import bisect
import datetime as _dt
from . import equal_highs_lows as E
from .order_block_2016 import ET
from .smt_cycle import _cycle

# timeframe-alignment.md section 2: execution timeframe -> allowed order-flow timeframes (the trader's table).
# 'M','W','D' are the monthly, weekly and daily CME candles; the others are intraday timeframes.
ORDER_FLOW_FOR_EXECUTION = {
    "4h": ["M"],
    "1h": ["W"],
    "15m": ["D"],
    "5m": ["4h"],            # row "4 hour / 15 min / 5 min or 1 min"
    "1m": ["4h", "1h"],      # rows "4 hour ... 5 min or 1 min" and "1 hour / 5 min / 1 min"
    "15s": ["15m"],
}


def order_flow_timeframes(execution):
    """Allowed order-flow timeframes for an execution timeframe, from the alignment table."""
    return list(ORDER_FLOW_FOR_EXECUTION[execution])


def order_flow_timeframe(execution):
    """The order-flow timeframe for an execution timeframe when the table gives exactly one; else ValueError."""
    opts = order_flow_timeframes(execution)
    if len(opts) != 1:
        raise ValueError("execution %s pairs with %s in the alignment table; the caller must choose" % (execution, opts))
    return opts[0]


def _tag(lv, source, label=None):
    lv = dict(lv)
    lv["source"] = source
    lv["bias"] = "buy-side" if lv["side"] == "high" else "sell-side"
    if label:
        lv["label"] = label
    return lv


# Time cycles (trader's choice). (label, length in minutes, how many of the most recent completed cycles stay live;
# None = every cycle of the current and the prior CME session). Boundaries come from smt_cycle._cycle: 90m starts at
# 01:00 ET, 4h at 18:00 ET, 6h at 00:00 ET, which is the same grid as 18:00, 00:00, 06:00, 12:00.
CYCLES = (("90m", 90, None), ("4h", 240, 2), ("6h", 360, 2))


def _session_date(t):
    """Date of the CME session a time belongs to: a time from 18:00 ET on is in the next day's session."""
    d = _dt.datetime.fromtimestamp(t, ET)
    return d.date() + _dt.timedelta(days=1) if d.hour >= 18 else d.date()


def _session_open(day):
    """Unix time of the 18:00 ET open of the CME session that closes on `day` (the previous calendar day, 18:00)."""
    p = day - _dt.timedelta(days=1)
    return int(_dt.datetime(p.year, p.month, p.day, 18, 0, tzinfo=ET).timestamp())


def _sessions_with_bars(ctx):
    """Dates of the CME sessions (18:00-17:00 ET) that have at least one bar, ascending."""
    if not ctx.bars:
        return []
    d = _dt.datetime.fromtimestamp(ctx.times[0], ET).date()
    last = _dt.datetime.fromtimestamp(ctx.times[-1], ET).date() + _dt.timedelta(days=1)
    out = []
    while d <= last:
        i = bisect.bisect_left(ctx.times, _session_open(d))
        if i < len(ctx.times) and ctx.times[i] < int(_dt.datetime(d.year, d.month, d.day, 17, tzinfo=ET).timestamp()):
            out.append(d)
        d += _dt.timedelta(days=1)
    return out


def _completed_cycles(ctx, length):
    """Cycles of `length` minutes that have bars and have ended by the end of the data, ascending: dict(start, end, high,
    low, last) with `last` the open of the cycle's last bar. A cycle whose start the data does not cover (the first
    bar of the data is after the cycle start; the 17:30 90m cycle is covered from the 18:00 open) is dropped."""
    out = []
    if not ctx.bars:
        return out
    _, s, e = _cycle(ctx.times[0], length)
    while e <= ctx.data_end:
        i, j = bisect.bisect_left(ctx.times, s), bisect.bisect_left(ctx.times, e)
        if j > i:
            st = _dt.datetime.fromtimestamp(s, ET)
            first = int(_dt.datetime(st.year, st.month, st.day, 18, tzinfo=ET).timestamp()) if st.hour == 17 else s
            if ctx.times[0] <= first:                               # data covers the start (17:30 90m: the 18:00 reopen)
                seg = ctx.bars[i:j]
                out.append(dict(start=int(s), end=int(e), high=max(b[1] for b in seg), low=min(b[2] for b in seg),
                                last=ctx.times[j - 1]))
        probe = int(e)
        while True:                                                 # always advance, even over a DST wall-clock quirk
            _, s, e2 = _cycle(probe, length)
            if e2 > e:
                break
            probe += 1800
        e = e2
    return out


def cycle_levels(ctx, source="cycle"):
    """High/low of the completed time cycles (CYCLES): exist from the cycle's end, live as described in CYCLES and in
    the module docstring (interpretation choice 7)."""
    out = []
    sessions = None
    for name, length, keep in CYCLES:
        cs = _completed_cycles(ctx, length)
        for n, c in enumerate(cs):
            if keep is None:
                sessions = _sessions_with_bars(ctx) if sessions is None else sessions
                k = bisect.bisect_left(sessions, _session_date(c["last"]))
                expires = _session_open(sessions[k + 2]) if k + 2 < len(sessions) else None
            else:
                expires = cs[n + keep]["end"] if n + keep < len(cs) else None
            label = "%s %s" % (name, _dt.datetime.fromtimestamp(c["start"], ET).strftime("%H:%M"))
            for side, price in (("high", c["high"]), ("low", c["low"])):
                out.append(E._level(ctx, side, price, name, source, label, c["start"], (name, c["start"]),
                                    c["end"], expires))
    return out


def liquidity(candles, tf, htf, orderflow_tf=None, tick=None, prior_bars=(), series=None, as_of=None):
    """All levels in the data from the five sources, for an execution chart of timeframe `tf`. `orderflow_tf` is the
    order-flow timeframe (a string) or several (a list); None (default) uses every order-flow timeframe the alignment
    table gives for `tf` (1m: 4h and 1h). Each level: price, side ('high'|'low'), bias ('buy-side'|'sell-side'),
    source ('htf'|'swing'|'session'|'cycle'|'equal'), label, group, time (wick or source candle open; a cycle's start), exists_from, expires
    (None: no expiry yet), swept_time, sweeps ([dict(time, session)], at most one), state ('resting'|'swept'),
    orderflow_tf (swing levels: the order-flow timeframe they came from; else None), tag (session levels:
    "<Session> <High|Low> <Mon>-<DD>"; else None). Clusters also carry `members`
    and `tolerance`. Levels that expired before being swept are not returned. Sorted by exists_from, then price.
    `as_of`, if set, computes strictly from data up to that time (bars opening before it; the data end is that time)."""
    if orderflow_tf is None:
        ofs = order_flow_timeframes(tf)
    elif isinstance(orderflow_tf, str):
        ofs = [orderflow_tf]
    else:
        ofs = list(dict.fromkeys(orderflow_tf))
    ctx = E.Ctx(candles, tf, htf, tick, prior_bars, series, as_of=as_of)
    out = []
    live = lambda l: not E.aged_out(ctx, l)          # expired unswept levels are not tracked (trader's choice)
    out += [_tag(l, "htf") for l in map(lambda l: E.finish(ctx, l), E.candle_levels(ctx)) if live(l)]
    for of in ofs:
        for l in E.swing_levels(ctx, of):
            if live(E.finish(ctx, l)):
                t = _tag(l, "swing")
                t["orderflow_tf"] = of
                out.append(t)
    out += [_tag(l, "session") for l in map(lambda l: E.finish(ctx, l), E.session_levels(ctx)) if live(l)]
    out += [_tag(l, "cycle") for l in map(lambda l: E.finish(ctx, l), cycle_levels(ctx)) if live(l)]
    out += [_tag(c, "equal") for c in E.equal_highs_lows(candles, tf, htf, tick, prior_bars, series, as_of=as_of)]
    for l in out:
        l.setdefault("orderflow_tf", None)
        l.setdefault("tag", None)
    out.sort(key=lambda l: (l["exists_from"], l["price"], l["source"], l["group"]))
    return out


def liquidity_at(levels, t, tf=None, htf=None, orderflow_tf=None, tick=None, prior_bars=(), series=None):
    """The page's list at time t (a candle's open time): levels that exist (exists_from <= t) and have not expired
    (t < expires). State is 'swept' when its sweep opened before t, else 'resting'. The last completed daily and weekly
    candles get label 'prior day' / 'prior week' in `prior`. If `tf` is given, `levels` is the chart candles and the
    list is computed strictly from data up to t (bars opening before t; the data end is t), so
    liquidity_at(data, t, tf, ...) == liquidity_at(data truncated to t, t, tf, ...). If `tf` is omitted, `levels` is a
    precomputed list and should have been built with data ending at t (pass as_of=t to liquidity)."""
    if tf is not None:
        levels = liquidity(levels, tf, htf or {}, orderflow_tf, tick, prior_bars, series, as_of=t)
    live = [l for l in levels if l["exists_from"] <= t and (l["expires"] is None or t < l["expires"])]
    out = []
    for l in live:
        l = dict(l)
        swept = l["swept_time"] is not None and l["swept_time"] < t
        l["state"] = "swept" if swept else "resting"
        l["sweeps"] = [s for s in l["sweeps"] if s["time"] < t]
        l["swept_time"] = l["sweeps"][0]["time"] if l["sweeps"] else None
        l["prior"] = None
        out.append(l)
    for g, name in (("D", "prior day"), ("W", "prior week")):
        cs = [l for l in out if l["source"] == "htf" and l["group"] == g]
        if cs:
            last = max(l["exists_from"] for l in cs)
            for l in cs:
                if l["exists_from"] == last:
                    l["prior"] = name
    return out


def resting_at(levels, t, tf=None, htf=None, orderflow_tf=None, tick=None, prior_bars=(), series=None):
    """Liquidity at t: the unswept levels of liquidity_at."""
    return [l for l in liquidity_at(levels, t, tf=tf, htf=htf, orderflow_tf=orderflow_tf, tick=tick,
                                    prior_bars=prior_bars, series=series) if l["state"] == "resting"]
