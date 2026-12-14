"""Change in state of delivery (CISD) detection, per the definition page.

Definition (see definitions/change-in-state-of-delivery.md). Bullish case; bearish is the mirror.
  Sweep:   a candle trades strictly beyond a resting level (levels, sweep and ETH/RTH rules of breaker.py `sweeps()`).
           A swept low can make a bullish CISD, a swept high a bearish one. That candle is candle 0.
  Run:     the LAST run of consecutive down-close candles (bearish: up-close) at or before the sweeping candle, even
           if up-close candles or dojis sit between it and the sweep, and even from before a weekend. The run must
           END within the `max_lookback` (default 20) candles before the sweep, or at the sweeping candle itself;
           it may start earlier. No such run, no CISD. A doji or an opposite close ends a run; a single candle can be a run.
  Level:   the OPEN of the run's first candle.
  Trigger: the first candle from candle 1 to candle `max_trigger` (default 20) that TRADES strictly beyond the level
           (bullish: high above it; bearish: low below it) AND, in the same candle, trades strictly back beyond the
           swept level (bullish: above the highest swept low; bearish: below the lowest swept high). A wick counts;
           a touch does not.
  FVG:     flag only. True when a same-direction gap has candle 1 at or after the sweeping candle and candle 2 at or
           before the trigger candle.
Returns CISDs only; no trade signals. Both 20s are discretionary choices by the trader, not an ICT number.
Candles are (time, open, high, low, close); `htf` and `prior_bars` as breaker.py.
"""
from __future__ import annotations

from . import order_block_2016 as N
from .breaker import sweeps
from .fair_value_gap import fair_value_gaps

DEFAULT_MAX_TRIGGER = 20
DEFAULT_MAX_LOOKBACK = 20


def changes_in_state_of_delivery(candles, htf, tick=None, max_trigger=DEFAULT_MAX_TRIGGER, prior_bars=(),
                                 max_lookback=DEFAULT_MAX_LOOKBACK):
    """Returns a list of dicts, one per CISD, ordered by trigger candle:
    direction ('bull'|'bear'), sweep {index, time, session, levels}, run {first_index, last_index, open, time},
    trigger_index, trigger_time, fvg (bool), gap (first qualifying gap or None). Indices refer to `candles`."""
    cs = [tuple(c[:5]) for c in candles]
    n = len(cs)
    k = lambda x: N._k(x, tick)
    down = lambda i: k(cs[i][4]) < k(cs[i][1])
    up = lambda i: k(cs[i][4]) > k(cs[i][1])
    gaps = sorted(fair_value_gaps(cs, tick=tick), key=lambda g: g["index"])
    out, seen = [], set()
    for (s, kind), lvls in sorted(sweeps(cs, htf, tick, prior_bars).items()):
        same = down if kind == "bull" else up
        last = s
        floor = max(0, s - max_lookback)
        while last >= floor and not same(last):
            last -= 1
        if last < floor:
            continue
        first = last
        while first - 1 >= 0 and same(first - 1):
            first -= 1
        lvl = cs[first][1]
        # the confirming candle must also trade back strictly beyond every swept level
        swept = max(lv["price"] for lv in lvls) if kind == "bull" else min(lv["price"] for lv in lvls)
        bar = max(k(lvl), k(swept)) if kind == "bull" else min(k(lvl), k(swept))
        trig = None
        for j in range(s + 1, min(n, s + max_trigger + 1)):
            if (k(cs[j][2]) > bar) if kind == "bull" else (k(cs[j][3]) < bar):
                trig = j
                break
        if trig is None or (kind, first, trig) in seen:
            continue
        seen.add((kind, first, trig))
        gap = next((g for g in gaps if g["kind"] == kind and g["index"] - 1 >= s and g["index"] <= trig), None)
        out.append(dict(
            direction=kind,
            sweep=dict(index=s, time=cs[s][0], session="ETH" if N.is_eth(cs[s][0]) else "RTH",
                       levels=[dict(side=lv["side"], price=lv["price"], tf=lv["tf"], src_time=lv["src_time"]) for lv in lvls]),
            run=dict(first_index=first, last_index=last, open=lvl, time=cs[first][0]),
            trigger_index=trig, trigger_time=cs[trig][0], fvg=gap is not None, gap=gap))
    out.sort(key=lambda m: (m["trigger_index"], m["direction"]))
    return out
