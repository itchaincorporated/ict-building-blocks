"""Inversion fair value gap (IFVG) detection, per the definition page.

Definition (see definitions/inversion-fair-value-gap.md). These are rule choices of this library, not ICT rules: ICT has not published
an exact IFVG rule. Bearish IFVG (from a bullish FVG) written out; the bullish IFVG is the mirror.
  Source gap:   a fair value gap from fair_value_gap.py (same edges, midpoint, tick grid, and `step` time-gap rule
                for the gap's own three candles, intraday only). Its zone is the FVG's combined zone, extended by
                any same-direction volume imbalance between its candles (needs the open; see fair_value_gap.py). A bullish FVG can only become a bearish IFVG and vice versa.
  Inversion:    the first candle whose CLOSE is strictly below the combined zone's low edge (bearish FVG: strictly
                above its high edge), i.e. the FVG's `close_through` event. A wick through with a close inside or at the edge
                does not invert. Earlier partial fills are allowed. The inversion candle must come within
                `max_invert` (default 30) candles of candle 3, counting candle 4 as 1. A close after a session or
                weekend time gap counts. No displacement required.
  Zone:         the FVG's whole combined zone (wick gap plus extending VIs), unchanged by partial fills;
                CE = its midpoint. Both inversion and retests use it.
  Retests:      from the candle after the inversion candle, a candle whose wick strictly enters the zone (bearish:
                high > zone low; bullish: low < zone high; touching the near edge is not entering). A run of
                consecutive candles in the zone is ONE retest, reported at its first candle; a new retest starts only
                after a candle that does not reach the zone. A touch on the invalidating candle counts.
  Invalidation: bearish: a later candle's high strictly above the highest high from candle 3 through the inversion
                candle (both included); bullish: a low strictly below the lowest low over that span. The IFVG ends
                on that candle and stays in the output as 'invalidated'.
  Expiry:       an IFVG not invalidated within `lookback` (default 120) candles after the inversion candle has
                expired on candle inversion_index + lookback. It is still returned, with state 'expired' and
                expired_index/expired_time set; it is never dropped, because dropping it would make whether an IFVG
                exists at its inversion candle depend on future candles (lookahead). An invalidation or retest after
                expiry is not recorded. If the data ends before the lookback is used up, the IFVG is returned as
                'active'. A causal user treats an IFVG as live from inversion_index through
                min(invalidated_index, expired_index) (whichever is set; neither set = still live at the data end).
Timeframe: fractal, the trader's choice; the code works on whatever single-timeframe candles it is given.
**The 30-candle inversion limit, the 120-candle lookback and the timeframe are the trader's choices, not ICT numbers.**
Not included: first-touch filtering, entries, stops, targets, the draw on liquidity, displacement.

Candles are dicts or tuples (time, high, low, close) or (time, open, high, low, close), as in fair_value_gap.py;
without opens there is no VI extension. Pass `tick` (e.g. 0.25) to compare on
the tick grid and `step` (seconds per candle) so the source FVG's three candles cannot span a time gap.
"""
from __future__ import annotations
from .fair_value_gap import fair_value_gaps, _k, _norm


def inversion_fair_value_gaps(candles, tick=None, step=None, max_invert=30, lookback=120):
    """Returns every IFVG (active, invalidated or expired; none dropped), sorted by inversion index. Each is a dict:
    kind ('bull'|'bear', the IFVG's direction), bottom, top, mid (CE), fvg (the source gap dict),
    inversion_index/inversion_time, invalidation_level, retests ([dict(index, time)]),
    state ('active'|'invalidated'|'expired'), invalidated_index/invalidated_time (None unless invalidated),
    expired_index/expired_time (None unless expired; expired_index = inversion_index + lookback), last_index (last
    candle the IFVG is tracked on: inversion_index + lookback). Live span: inversion_index .. min(invalidated_index,
    expired_index)."""
    cs = _norm(candles)
    out = []
    for g in fair_value_gaps(candles, tick=tick, step=step):  # original candles, so opens reach the VI extension
        ct = g["close_through"]
        c3 = g["confirmed_index"]
        if ct is None or ct["index"] - c3 > max_invert:
            continue  # the first close-through is the inversion; too late (or none) means never an IFVG
        j = ct["index"]
        bot, top = g["bottom"], g["top"]
        span = cs[c3:j + 1]
        if g["kind"] == "bull":
            kind, level = "bear", max(c[1] for c in span)
        else:
            kind, level = "bull", min(c[2] for c in span)
        ifvg = {"kind": kind, "bottom": bot, "top": top, "mid": (bot + top) / 2, "fvg": g,
                "inversion_index": j, "inversion_time": cs[j][0], "invalidation_level": level,
                "retests": [], "state": "active", "invalidated_index": None, "invalidated_time": None,
                "expired_index": None, "expired_time": None, "last_index": j + lookback}
        inside = False
        expired = True
        for m in range(j + 1, j + lookback + 1):
            if m >= len(cs):
                expired = False  # data ended inside the lookback: still active
                break
            t, h, l, _ = cs[m]
            touch = _k(h, tick) > _k(bot, tick) if kind == "bear" else _k(l, tick) < _k(top, tick)
            if touch and not inside:
                ifvg["retests"].append({"index": m, "time": t})
            inside = touch
            if (kind == "bear" and _k(h, tick) > _k(level, tick)) or (kind == "bull" and _k(l, tick) < _k(level, tick)):
                ifvg.update(state="invalidated", invalidated_index=m, invalidated_time=t)
                expired = False
                break
        if expired:  # lookback used up unswept: kept and marked, never dropped (dropping it = lookahead)
            ifvg.update(state="expired", expired_index=j + lookback, expired_time=cs[j + lookback][0])
        out.append(ifvg)
    out.sort(key=lambda x: (x["inversion_index"], x["fvg"]["index"]))
    return out
