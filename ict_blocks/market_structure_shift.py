"""Market structure shift (MSS) detection, per the definition page.

Definition (see definitions/market-structure-shift.md). Bullish case; bearish is the mirror.
  Sweep:   a candle trades strictly beyond a resting level (the level, sweep and ETH/RTH rules of breaker.py
           `sweeps()`). A swept low can make a bullish MSS, a swept high a bearish one. That candle is candle 0.
  Swing:   the most recent swing HIGH (bearish: swing LOW), per swing_points.py, on the candles given, that is
           confirmed before the sweeping candle (confirmed_index < sweeping candle).
  Break:   the first candle from candle 1 to candle `max_break` (default 20) whose CLOSE is strictly beyond the swing
           (bullish above, bearish below). A wick alone does not count. The sweeping candle cannot break.
           The same candle must also trade strictly back beyond every swept level (bullish: high above the highest
           swept low; bearish: low below the lowest swept high). A touch does not count.
  FVG:     flag only. True when a same-direction fair value gap has candle 1 at or after the sweeping candle and
           candle 2 at or before the breaking candle.
Returns MSSs only; no trade signals. The 20 is a discretionary choice by the trader, not an ICT number.
Candles are (time, open, high, low, close), time = candle open in unix seconds UTC; `htf` and `prior_bars` as breaker.py.
"""
from __future__ import annotations

from . import order_block_2016 as N
from .breaker import sweeps
from .swing_points import swing_highs, swing_lows
from .fair_value_gap import fair_value_gaps

DEFAULT_MAX_BREAK = 20


def market_structure_shifts(candles, htf, tick=None, max_break=DEFAULT_MAX_BREAK, prior_bars=()):
    """Returns a list of dicts, one per MSS, in order of the breaking candle:
    direction ('bull'|'bear'), sweep {index, time, session, levels}, swing {index, price, time, confirmed_index},
    break_index, break_time, fvg (bool), gap (first qualifying gap or None). Indices refer to `candles`."""
    cs = [tuple(c[:5]) for c in candles]
    n = len(cs)
    k = lambda x: N._k(x, tick)
    sw_in = [(c[0], c[2], c[3]) for c in cs]
    sh, sl = swing_highs(sw_in, tick), swing_lows(sw_in, tick)
    gaps = sorted(fair_value_gaps([(c[0], c[1], c[2], c[3], c[4]) for c in cs], tick=tick), key=lambda g: g["index"])
    out, seen = [], set()
    for (s, kind), lvls in sorted(sweeps(cs, htf, tick, prior_bars).items()):
        pool = sh if kind == "bull" else sl
        cand = [w for w in pool if w["confirmed_index"] < s]
        if not cand:
            continue
        w = max(cand, key=lambda w: w["index"])
        # the breaking candle must also trade back strictly beyond every swept level (same candle)
        bar = k(max(lv["price"] for lv in lvls)) if kind == "bull" else k(min(lv["price"] for lv in lvls))
        brk = None
        for j in range(s + 1, min(n, s + max_break + 1)):
            c = k(cs[j][4])
            if (c > k(w["price"]) and k(cs[j][2]) > bar) if kind == "bull" else (c < k(w["price"]) and k(cs[j][3]) < bar):
                brk = j
                break
        if brk is None or (kind, w["index"], brk) in seen:
            continue
        seen.add((kind, w["index"], brk))
        gap = next((g for g in gaps if g["kind"] == kind and g["index"] - 1 >= s and g["index"] <= brk), None)
        out.append(dict(
            direction=kind,
            sweep=dict(index=s, time=cs[s][0], session="ETH" if N.is_eth(cs[s][0]) else "RTH",
                       levels=[dict(side=lv["side"], price=lv["price"], tf=lv["tf"], src_time=lv["src_time"]) for lv in lvls]),
            swing=dict(index=w["index"], price=w["price"], time=w["time"], confirmed_index=w["confirmed_index"]),
            break_index=brk, break_time=cs[brk][0], fvg=gap is not None, gap=gap))
    out.sort(key=lambda m: (m["break_index"], m["direction"]))
    return out
