"""2022 order block detection, per the definition page.

Definition (see definitions/order-block-2022.md). Work on one timeframe's candles at a time.
  Run:    maximal sequence of consecutive candles that all close the same direction.
          A candle with close == open ends the run. A single candle can be a run.
  Type:   down-close run -> potential BULLISH block; up-close run -> potential BEARISH block.
  Zone:   combined bodies (wicks excluded). Bullish: [lowest close, highest open].
          Bearish: [lowest open, highest close]. Mean threshold = midpoint.
  Flip:   first candle after the run whose CLOSE is through the OPEN of the run's FIRST candle
          (bullish: close above it; bearish: close below it). A wick alone does not count.
  FVG:    a same-direction fair value gap (see fair_value_gap.py) with
            - candle 1 at or after the run's first candle,
            - candle 1's full wick-to-wick range touching the zone (an exact edge touch counts),
            - candle 2 or candle 3 closing strictly beyond the zone (bullish: above; bearish: below),
              and that closing candle after the run's last candle,
            - candle 3 after the run's last candle.
  Confirmed on max(flip candle, gap candle 3). The earliest qualifying gap is used.
  Cap:    confirmation must be at most `max_distance` (default 30) candles after the run's last candle.
  Every run is its own block; overlapping blocks are all kept.
Not part of the definition: failed-block rule, structure-shift requirement, freshness, fill rule.

Candles are dicts or tuples: (time, open, high, low, close). Pass `tick` (e.g. 0.25) to compare
prices on the tick grid, and `step` (seconds per candle) so opening gaps never make an FVG.
Runs are counted over the candles given; the caller decides what sequence that is.
"""
from __future__ import annotations

from .fair_value_gap import fair_value_gaps


def _k(p, tick):
    return round(p / tick) if tick else p


def _norm(candles):
    out = []
    for c in candles:
        if isinstance(c, dict):
            out.append((c["time"], c["open"], c["high"], c["low"], c["close"]))
        else:
            out.append(tuple(c[:5]))
    return out


def order_blocks_2022(candles, tick=None, step=None, max_distance=30):
    cs = _norm(candles)
    n = len(cs)
    gaps = fair_value_gaps([(t, h, l, c) for t, o, h, l, c in cs], tick=tick, step=step)
    k = lambda p: _k(p, tick)
    res = []
    i = 0
    while i < n:
        o, c = cs[i][1], cs[i][4]
        if k(c) == k(o):
            i += 1
            continue
        down = k(c) < k(o)
        a = b = i
        while b + 1 < n and (k(cs[b + 1][4]) < k(cs[b + 1][1]) if down else k(cs[b + 1][4]) > k(cs[b + 1][1])):
            b += 1
        i = b + 1
        if down:  # bullish block: down-close run
            top = max(cs[j][1] for j in range(a, b + 1))
            bot = min(cs[j][4] for j in range(a, b + 1))
        else:
            top = max(cs[j][4] for j in range(a, b + 1))
            bot = min(cs[j][1] for j in range(a, b + 1))
        ref = cs[a][1]
        flip = next((j for j in range(b + 1, n)
                     if (k(cs[j][4]) > k(ref) if down else k(cs[j][4]) < k(ref))), None)
        if flip is None:
            continue
        best = None
        for g in gaps:
            if g["kind"] != ("bull" if down else "bear"):
                continue
            c1, c3 = g["index"] - 1, g["index"] + 1
            if c1 < a or c3 <= b:
                continue
            if not (k(cs[c1][3]) <= k(top) and k(cs[c1][2]) >= k(bot)):
                continue  # candle 1's wick-to-wick range must touch the zone
            beyond = (lambda j: k(cs[j][4]) > k(top)) if down else (lambda j: k(cs[j][4]) < k(bot))
            if not any(j > b and beyond(j) for j in (c3 - 1, c3)):
                continue  # candle 2 or candle 3 must close beyond the zone
            if best is None or c3 < best[0]:
                best = (c3, g)
        if best is None:
            continue
        c3, g = best
        conf = max(flip, c3)
        if conf - b > max_distance:
            continue
        res.append({
            "kind": "bull" if down else "bear",
            "run_start": a, "run_end": b,
            "run_start_time": cs[a][0], "run_end_time": cs[b][0],
            "top": top, "bottom": bot, "mean_threshold": (top + bot) / 2,
            "ref_open": ref,
            "flip_index": flip, "flip_time": cs[flip][0],
            "gap_candle1_index": c3 - 2, "gap_candle2_index": c3 - 1, "gap_candle3_index": c3,
            "gap_bottom": g["bottom"], "gap_top": g["top"],
            "confirm_index": conf, "confirm_time": cs[conf][0],
        })
    return res
