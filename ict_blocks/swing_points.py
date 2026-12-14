"""Swing high / swing low detection per the definition page.

Definition (see definitions/swing-points.md):
  1. Work on one timeframe's candles at a time (fractal, timeframe dependent).
  2. For swing HIGHS: collapse any run of ADJACENT candles whose highs are exactly
     equal into one candle (run can be any length). Its timestamp is the FIRST
     candle of the run.
  3. A collapsed candle is a swing high if its high is STRICTLY greater than the
     high of the collapsed candle before it and the one after it.
  4. Swing LOWS: same with exact equal lows and strictly lower.
  5. Equal highs separated by a lower candle are NOT collapsed. If each is strictly
     higher than its own neighbours, both are swing highs (they share the candle
     between them).
  Highs and lows are collapsed independently of each other.

Candles are dicts or tuples: (time, high, low). Pass `tick` (e.g. 0.25) to compare
prices on the tick grid so float noise cannot break "exactly equal".
"""
from __future__ import annotations


def _key(price, tick):
    return round(price / tick) if tick else price


def _collapse(candles, field, tick):
    """Return list of runs: (first_index, last_index, price) for adjacent equal values."""
    runs = []
    for i, c in enumerate(candles):
        p = c[field]
        if runs and _key(runs[-1][2], tick) == _key(p, tick):
            runs[-1][1] = i
        else:
            runs.append([i, i, p])
    return runs


def _norm(candles):
    out = []
    for c in candles:
        if isinstance(c, dict):
            out.append({"time": c["time"], "high": c["high"], "low": c["low"]})
        else:
            t, h, l = c[0], c[1], c[2]
            out.append({"time": t, "high": h, "low": l})
    return out


def _swings(candles, field, higher, tick):
    cs = _norm(candles)
    runs = _collapse(cs, field, tick)
    res = []
    for r in range(1, len(runs) - 1):
        p_prev, p, p_next = runs[r - 1][2], runs[r][2], runs[r + 1][2]
        ok = (p > p_prev and p > p_next) if higher else (p < p_prev and p < p_next)
        if ok:
            res.append({
                "time": cs[runs[r][0]]["time"],          # first candle of the run
                "index": runs[r][0],
                "price": p,
                "run_len": runs[r][1] - runs[r][0] + 1,
                # known only once the first candle of the next collapsed candle prints
                "confirmed_index": runs[r + 1][0],
                "confirmed_time": cs[runs[r + 1][0]]["time"],
            })
    return res


def swing_highs(candles, tick=None):
    return _swings(candles, "high", True, tick)


def swing_lows(candles, tick=None):
    return _swings(candles, "low", False, tick)
