"""Balanced price range (BPR) detection.

Definition (see definitions/balanced-price-range.md). Concept from ICT (Inner Circle Trader).

  A BPR is the overlap of two fair value gaps (fair_value_gap.py) in opposite directions.
    Pair:     one bullish FVG and one bearish FVG, found on the same candles. Two FVGs in the
              same direction never form a BPR.
    Order:    the earlier FVG is the one whose candle 3 closes first (smaller confirmed_index).
              The later FVG's candle 1 must come after the earlier FVG's candle 3, so the two
              patterns share no candle.
    Distance: the later FVG's candle 3 is at most `max_bars` candles after the earlier FVG's
              candle 3 (default 20, a parameter choice; None = no limit).
    Overlap:  bottom = max(of the two bottoms), top = min(of the two tops). The top must be
              strictly above the bottom on the tick grid; zones that only touch do not overlap.
    Zone:     [bottom, top]; midpoint = (bottom + top) / 2.
    Exists:   once the later FVG's candle 3 has closed. Stamped with that candle.
    States:   'active' until a later candle CLOSES strictly outside the zone (below the bottom or
              above the top); then 'invalidated', with the candle and which side it closed through.
              Wicks outside the zone, and closes exactly at an edge, do not invalidate it.
              From the candle after the later FVG's candle 3 onward, the first candle whose wick
              enters the zone (strictly past the near edge it comes from) is reported as
              `first_wick_in`.

  The FVG zones are the ones fair_value_gaps() returns: the combined zone, including any
  same-direction volume-imbalance extension when the candles include the open. Pass
  `core=True` to use the wick-only core zone of each FVG instead.

  Zero lookahead: a BPR is reported only once its later FVG is complete, and its state at a
  candle uses only candles up to that candle. Fill events of the FVGs themselves, which look
  ahead, are not used.

  Not included: entries, stops, targets.

Candles are dicts or tuples: (time, open, high, low, close) or (time, high, low, close).
Pass `tick` (e.g. 0.25) to compare prices on the tick grid, and `step` (seconds per candle)
for the FVG time-gap rule.
"""
from __future__ import annotations

from .fair_value_gap import fair_value_gaps, _k, _norm


def balanced_price_ranges(candles, tick=None, step=None, max_bars=20, core=False):
    """Every BPR, ordered by the candle where it comes into existence.

    Each is a dict: bottom, top, mid, bull_fvg, bear_fvg (the two FVG dicts), first_kind
    ('bull'|'bear': direction of the earlier FVG), second_kind, index/time (later FVG's candle 3),
    state ('active'|'invalidated'), invalidated_index/invalidated_time/invalidated_side
    ('below'|'above' or None), first_wick_in (dict(index, time) or None).
    """
    cs = _norm(candles)
    gaps = fair_value_gaps(candles, tick=tick, step=step, max_after=0)
    for g in gaps:
        g["_b"], g["_t"] = (g["core_bottom"], g["core_top"]) if core else (g["bottom"], g["top"])
    bulls = [g for g in gaps if g["kind"] == "bull"]
    bears = [g for g in gaps if g["kind"] == "bear"]
    out = []
    for bu in bulls:
        for be in bears:
            if bu["confirmed_index"] < be["confirmed_index"]:
                first, second = bu, be
            else:
                first, second = be, bu
            if second["index"] - 1 <= first["confirmed_index"]:
                continue  # the later FVG's candle 1 is not after the earlier FVG's candle 3
            if max_bars is not None and second["confirmed_index"] - first["confirmed_index"] > max_bars:
                continue
            bot = max(bu["_b"], be["_b"])
            top = min(bu["_t"], be["_t"])
            if not _k(top, tick) > _k(bot, tick):
                continue
            c3 = second["confirmed_index"]
            r = {"bottom": bot, "top": top, "mid": (bot + top) / 2,
                 "bull_fvg": bu, "bear_fvg": be,
                 "first_kind": first["kind"], "second_kind": second["kind"],
                 "index": c3, "time": cs[c3][0],
                 "state": "active", "invalidated_index": None, "invalidated_time": None,
                 "invalidated_side": None, "first_wick_in": None}
            for j in range(c3 + 1, len(cs)):
                _, h, l, c = cs[j]
                if r["first_wick_in"] is None and (_k(l, tick) < _k(top, tick)) and (_k(h, tick) > _k(bot, tick)):
                    r["first_wick_in"] = {"index": j, "time": cs[j][0]}
                if _k(c, tick) < _k(bot, tick) or _k(c, tick) > _k(top, tick):
                    r.update(state="invalidated", invalidated_index=j, invalidated_time=cs[j][0],
                             invalidated_side="below" if _k(c, tick) < _k(bot, tick) else "above")
                    break
            out.append(r)
    for r in out:
        for g in (r["bull_fvg"], r["bear_fvg"]):
            g.pop("_b", None)
            g.pop("_t", None)
    return sorted(out, key=lambda r: (r["index"], r["bottom"], r["top"]))
