"""Volume imbalance (VI) detection, per the definition page.

Definition (see definitions/volume-imbalance.md). ICT called this a "common gap" (2016); the name "volume
imbalance" is not in the library's sources. Bullish written out; bearish is the mirror.
  Pattern:  two consecutive candles 1, 2. Body = [min(open, close), max(open, close)].
            Bullish VI: body bottom of candle 2 STRICTLY above body top of candle 1 (bearish: body top of candle 2
            strictly below body bottom of candle 1). Wicks and candle colours don't matter. No minimum size (one
            tick counts); touching bodies are not a gap. Time gaps, below the daily only: on an intraday timeframe
            (pass `step` = seconds per candle, < 86400) two candles not exactly `step` apart span a session or
            weekend break and form an opening gap, not a VI. On daily and higher (`step` >= 86400, or step=None)
            there is no time-gap check: consecutive daily/weekly/monthly candles can form a VI across a weekend
            or holiday (trader's choice).
  Zone:     the gap between the bodies: bottom = top of the lower body, top = bottom of the higher body. No CE.
            Stamped at candle 2; exists once candle 2 has closed.
  Fill:     a later candle (from the one after candle 2) whose CLOSE is strictly beyond the far edge
            (bullish: below the zone low; bearish: above the zone high). Wicks through and closes inside or at the
            edge are not fills. States: 'resting', 'filled'.
            There is no expiry: a VI stays 'resting' until it is filled.
**The timeframe is the trader's choice, not an ICT rule.** The library uses the chart's own timeframe.
Relation to FVG: VIs are reported on their own here. A VI between a tracked FVG's three candles extends that FVG's zone
to the VI's edge (confirmed); the FVG code will add this later.

Candles are dicts or tuples (time, open, high, low, close). Pass `tick` (e.g. 0.25) to compare on the tick grid.
"""
from __future__ import annotations


def _k(p, tick):
    return round(p / tick) if tick else p


def _norm(candles):
    out = []
    for c in candles:
        if isinstance(c, dict):
            out.append((c["time"], c["open"], c["high"], c["low"], c["close"]))
        else:
            out.append((c[0], c[1], c[2], c[3], c[4]))
    return out


DAILY = 86400  # seconds; the time-gap rule applies only to timeframes below this


def volume_imbalances(candles, tick=None, step=None):
    """Returns every VI (resting or filled), in order of candle 2. Each is a dict: kind ('bull'|'bear'),
    time/index (candle 2), bottom, top, state, filled_index/filled_time (None if resting)."""
    cs = _norm(candles)
    res = []
    for i in range(1, len(cs)):
        t1, o1, _, _, c1 = cs[i - 1]
        t2, o2, _, _, c2 = cs[i]
        if step is not None and step < DAILY and t2 - t1 != step:
            continue  # intraday only: opening gap across a session/weekend break is not a VI
        lo1, hi1, lo2, hi2 = min(o1, c1), max(o1, c1), min(o2, c2), max(o2, c2)
        if _k(lo2, tick) > _k(hi1, tick):
            kind, bot, top = "bull", hi1, lo2
        elif _k(hi2, tick) < _k(lo1, tick):
            kind, bot, top = "bear", hi2, lo1
        else:
            continue
        v = {"kind": kind, "time": t2, "index": i, "bottom": bot, "top": top, "state": "resting",
             "filled_index": None, "filled_time": None}
        for j in range(i + 1, len(cs)):
            c = cs[j][4]
            if (kind == "bull" and _k(c, tick) < _k(bot, tick)) or (kind == "bear" and _k(c, tick) > _k(top, tick)):
                v.update(state="filled", filled_index=j, filled_time=cs[j][0])
                break
        res.append(v)
    return res
