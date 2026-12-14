"""Suspension block (SB) detection, per the definition page.

Definition (see definitions/suspension-block.md). The term comes from ICT's 2025-26 lectures, which
state no exact rule, and these are rule choices of this library. Bullish written out; bearish is the mirror.
  Pattern:      a block of 1 to `max_candles` (default 5, the trader's choice) consecutive candles with a bullish
                volume imbalance (volume_imbalance.py) just below it, between the candle before the block and the
                block's first candle, and a bullish VI just above it, between the block's last candle and the candle
                after it (the exit candle). No VI of either direction between the block's own candles: two VIs
                with another VI between them are not one block (the block splits into the smaller blocks).
                Bearish: both VIs bearish. VIs follow the VI rules, including the time-gap (`step`) rule, which
                applies only below the daily (step < 86400); daily and higher SBs can span weekends/holidays.
                The lower VI must lie wholly below the upper VI (lower VI top <= upper VI bottom); if the block's
                bodies drift back so the two VIs overlap or swap places, it is not an SB.
  Zone:         from the outer edge of the lower VI to the outer edge of the upper VI (both gaps inside).
                Bullish: entry VI bottom to exit VI top; bearish: exit VI bottom to entry VI top. CE = midpoint.
                Exists once the exit candle has closed.
  Invalidation: a later candle (after the exit candle) whose CLOSE is strictly beyond the far side of the zone:
                bullish below the zone low, bearish above the zone high. States 'active', 'invalidated'.
  Retests:      from the candle after the exit candle, a candle whose wick strictly enters the zone (bullish: low <
                zone top; bearish: high > zone bottom; a near-edge touch is not entering). A run of consecutive
                candles in the zone is ONE retest, reported at its first candle. A touch on the invalidating candle
                counts; nothing after it is reported.
  No expiry.
**The 5-candle maximum and the timeframe are the trader's choices, not ICT rules.** The library uses the chart's
own timeframe.

Candles are dicts or tuples (time, open, high, low, close). `tick` and `step` are passed to volume_imbalances.
"""
from __future__ import annotations
from .volume_imbalance import volume_imbalances, _k, _norm


def suspension_blocks(candles, tick=None, step=None, max_candles=5):
    """Returns every SB, in order of the exit candle. Each is a dict: kind ('bull'|'bear'), first_index/last_index
    (the block's candles), exit_index/exit_time (candle after the block; the SB exists once it closes), bottom, top,
    mid (CE), entry_vi, exit_vi (the VI dicts), state ('active'|'invalidated'), invalidated_index/invalidated_time,
    retests ([dict(index, time)])."""
    cs = _norm(candles)
    vis = volume_imbalances(cs, tick=tick, step=step)
    res = []
    for a, b in zip(vis, vis[1:]):  # consecutive VIs only: any VI in between would split the block
        n = b["index"] - a["index"]  # block = candles a.index .. b.index-1
        if a["kind"] != b["kind"] or not 1 <= n <= max_candles:
            continue
        kind = a["kind"]
        lower, upper = (a, b) if kind == "bull" else (b, a)
        if _k(lower["top"], tick) > _k(upper["bottom"], tick):
            continue  # the block drifted back so the "lower" VI is not below the "upper" one: no SB (see page sec. 1)
        bot, top = (a["bottom"], b["top"]) if kind == "bull" else (b["bottom"], a["top"])
        x = b["index"]
        sb = {"kind": kind, "first_index": a["index"], "last_index": x - 1, "exit_index": x, "exit_time": cs[x][0],
              "bottom": bot, "top": top, "mid": (bot + top) / 2, "entry_vi": a, "exit_vi": b,
              "state": "active", "invalidated_index": None, "invalidated_time": None, "retests": []}
        inside = False
        for j in range(x + 1, len(cs)):
            t, _, h, l, c = cs[j]
            touch = _k(l, tick) < _k(top, tick) if kind == "bull" else _k(h, tick) > _k(bot, tick)
            if touch and not inside:
                sb["retests"].append({"index": j, "time": t})
            inside = touch
            if (kind == "bull" and _k(c, tick) < _k(bot, tick)) or (kind == "bear" and _k(c, tick) > _k(top, tick)):
                sb.update(state="invalidated", invalidated_index=j, invalidated_time=t)
                break
        res.append(sb)
    return res
