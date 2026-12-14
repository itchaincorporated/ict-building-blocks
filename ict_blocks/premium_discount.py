"""Premium and discount, per the definition page.

Definition (see definitions/premium-discount.md):
  Range = one swing high and one swing low from the confirmed swing points (swing_points.py) of the timeframe used.
    weekly / monthly: the most recent confirmed swing high and the most recent confirmed swing low.
    daily: lookback 20, 40 or 60 candles; 1h and 4h: lookback 120 candles. Within the window (the last N candles
      ending with the latest one) take the highest confirmed swing high and the lowest confirmed swing low.
      A swing counts if its candle is inside the window and it is confirmed by the latest candle.
  EQ = (high + low) / 2.  Premium: strictly above EQ.  Discount: strictly below EQ.  EQ itself is neither.
  A level beyond the range is still classified (above the high = premium, below the low = discount); depth > 1.
The lookbacks are discretionary choices by the trader, not ICT recommendations.
"""
from __future__ import annotations
from .swing_points import swing_highs, swing_lows

LOOKBACK = {"D": (20, 40, 60), "1h": (120,), "4h": (120,)}


def _k(p, tick):
    return round(p / tick) if tick else p


def dealing_range(candles, lookback=None, tick=None):
    """candles: dicts or tuples (time, high, low). lookback=None -> most recent swing high and low (weekly/monthly).
    Returns dict(high, low, eq, high_swing, low_swing) or None when the window has no confirmed swing high or low.
    Swings are those known by the last candle of `candles`."""
    n = len(candles)
    if n == 0:
        return None
    last = n - 1
    lo = 0 if lookback is None else max(0, n - lookback)
    hs = [s for s in swing_highs(candles, tick) if lo <= s["index"] <= last and s["confirmed_index"] <= last]
    ls = [s for s in swing_lows(candles, tick) if lo <= s["index"] <= last and s["confirmed_index"] <= last]
    if not hs or not ls:
        return None
    if lookback is None:
        h, l = max(hs, key=lambda s: s["index"]), max(ls, key=lambda s: s["index"])
    else:
        h = max(hs, key=lambda s: (_k(s["price"], tick), -s["index"]))   # highest; tie -> earliest
        l = min(ls, key=lambda s: (_k(s["price"], tick), s["index"]))    # lowest; tie -> earliest
    return dict(high=h["price"], low=l["price"], eq=(h["price"] + l["price"]) / 2, high_swing=h, low_swing=l)


def classify(price, rng, tick=None):
    """('premium'|'discount'|'eq', depth). depth is 0 at EQ and 1 at the range end; above 1 beyond the range."""
    p, eq, h, l = (_k(x, tick) for x in (price, rng["eq"], rng["high"], rng["low"]))
    if p > eq:
        return "premium", (price - rng["eq"]) / (rng["high"] - rng["eq"]) if rng["high"] != rng["eq"] else float("inf")
    if p < eq:
        return "discount", (rng["eq"] - price) / (rng["eq"] - rng["low"]) if rng["eq"] != rng["low"] else float("inf")
    return "eq", 0.0
