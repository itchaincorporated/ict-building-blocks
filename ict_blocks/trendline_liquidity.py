"""Trendline liquidity detection, per definitions/trendline-liquidity.md.

A rising (bearish) or falling (bullish) diagonal of confirmed swing points marks resting
stops beyond the line. The stops beyond it are a draw on liquidity: S1 (the extreme swing
that started the line) is the take-profit target while the line is still unraided. Some
students call the post-break run LRLR; that naming is student usage, not an official term.

Rules (bearish = rising line of swing lows; bullish is the mirror with swing highs):
  1. At least `min_touches` confirmed chart-timeframe swings (default 3), from swing_points.py.
  2. Touches are a contiguous run of swing lows (bear) / highs (bull) in detection order.
  3. Prices are strictly rising lows (bear) / falling highs (bull).
  4. Between consecutive touches Sa and Sb, no candle from Sa.index+1 through Sb.index trades
     strictly beyond Sa (bear: low < Sa.price; bull: high > Sa.price). Closes through the
     diagonal itself are allowed.
  5. Line fit: the unique line through S1 and Sn in (bar_index, price). Absolute tolerance is
     `atr_mult * ATR(atr_period)` at Sn (default atr_mult=0.5, atr_period=14). ATR is the
     simple average of True Range over the last `atr_period` candles ending at Sn. Every
     intermediate touch must lie within that tolerance of the line price at its bar index.
     S1 and Sn sit on the line by construction.
  6. Minimum length: Sn.index - S1.index >= `min_length` (default 15 candles).
  7. Taken / raided: the first candle AFTER Sn whose range trades strictly beyond S1 (bear:
     low < S1; bull: high > S1). A wick is enough; no close beyond S1 is required. That is
     when the target at S1 has been reached. `taken_index` is that bar, or None if the data
     ends first.
  8. Chart's timeframe only: pass that timeframe's candles.

Candles: dicts with time/high/low[/close], or tuples (time, high, low), (time, high, low, close),
or (time, open, high, low, close). Pass `tick` (e.g. 0.25) so swing equality and beyond-checks
use the tick grid.
"""
from __future__ import annotations
from .swing_points import swing_highs, swing_lows


def _k(price, tick):
    return round(price / tick) if tick else price


def _ohlc(candles):
    """List of (time, high, low, close) plus parallel arrays."""
    highs, lows, closes, times = [], [], [], []
    for c in candles:
        if isinstance(c, dict):
            t, h, l = c["time"], c["high"], c["low"]
            cl = c["close"] if "close" in c else (h + l) / 2.0
        else:
            if len(c) >= 5:          # (t, o, h, l, c)
                t, h, l, cl = c[0], c[2], c[3], c[4]
            elif len(c) == 4:        # (t, h, l, c)
                t, h, l, cl = c[0], c[1], c[2], c[3]
            else:                    # (t, h, l)
                t, h, l = c[0], c[1], c[2]
                cl = (h + l) / 2.0
        highs.append(h)
        lows.append(l)
        closes.append(cl)
        times.append(t)
    hl = [(times[i], highs[i], lows[i]) for i in range(len(times))]
    return hl, highs, lows, closes, times


def _line_price(x1, y1, xn, yn, x):
    if xn == x1:
        return y1
    return y1 + (yn - y1) * (x - x1) / (xn - x1)


def _beyond(price, level, kind, tick):
    """True if `price` has traded strictly beyond `level` for this kind."""
    if kind == "bear":
        return _k(price, tick) < _k(level, tick)
    return _k(price, tick) > _k(level, tick)


def _structure_holds(kind, touches, highs, lows, tick):
    """Between each consecutive pair, price must not trade beyond the earlier swing."""
    for a, b in zip(touches, touches[1:]):
        ia, ib, pa = a["index"], b["index"], a["price"]
        for i in range(ia + 1, ib + 1):
            px = lows[i] if kind == "bear" else highs[i]
            if _beyond(px, pa, kind, tick):
                return False
    return True


def atr_at(highs, lows, closes, end_index, period=14):
    """Simple average of True Range over up to `period` candles ending at end_index.

    True Range at i (i>=1) is max(high-low, |high-prev_close|, |low-prev_close|).
    At i==0 only high-low is available. If fewer than `period` candles exist before
    end_index, the average uses what is available (at least the end candle).
    """
    if end_index < 0 or end_index >= len(highs):
        raise ValueError("end_index out of range")
    if end_index == 0:
        return float(highs[0] - lows[0])
    start = max(1, end_index - period + 1)
    total = 0.0
    n = 0
    for i in range(start, end_index + 1):
        tr = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )
        total += tr
        n += 1
    return total / n if n else float(highs[end_index] - lows[end_index])


def _on_line(kind, touches, tol, tick):
    """Line through S1 and Sn; every intermediate within absolute `tol` of the line."""
    s1, sn = touches[0], touches[-1]
    x1, y1 = s1["index"], s1["price"]
    xn, yn = sn["index"], sn["price"]
    if xn == x1:
        return False
    for t in touches[1:-1]:
        expected = _line_price(x1, y1, xn, yn, t["index"])
        if tick:
            if abs(_k(t["price"], tick) - _k(expected, tick)) * tick > tol + 1e-12:
                return False
        else:
            if abs(t["price"] - expected) > tol + 1e-12:
                return False
    return True


def _prices_ordered(kind, touches, tick):
    for a, b in zip(touches, touches[1:]):
        if kind == "bear":
            if not (_k(b["price"], tick) > _k(a["price"], tick)):
                return False
        else:
            if not (_k(b["price"], tick) < _k(a["price"], tick)):
                return False
    return True


def _find_taken(kind, s1_price, after_index, highs, lows, times, tick):
    for i in range(after_index + 1, len(times)):
        px = lows[i] if kind == "bear" else highs[i]
        if _beyond(px, s1_price, kind, tick):
            return i, times[i]
    return None, None


def _pack(kind, touches, tol, atr, atr_mult, highs, lows, times, tick):
    s1, sn = touches[0], touches[-1]
    taken_i, taken_t = _find_taken(kind, s1["price"], sn["index"], highs, lows, times, tick)
    return {
        "kind": kind,
        "touches": [{"index": t["index"], "time": t["time"], "price": t["price"]} for t in touches],
        "s1_index": s1["index"], "s1_time": s1["time"], "s1_price": s1["price"],
        "sn_index": sn["index"], "sn_time": sn["time"], "sn_price": sn["price"],
        "n_touches": len(touches),
        "length": sn["index"] - s1["index"],
        "tolerance": tol,
        "atr": atr,
        "atr_mult": atr_mult,
        "line": {"x1": s1["index"], "y1": s1["price"], "xn": sn["index"], "yn": sn["price"]},
        "taken_index": taken_i,
        "taken_time": taken_t,
    }


def _detect_side(kind, swings, highs, lows, closes, times,
                 min_touches, atr_mult, atr_period, min_length, tick):
    out = []
    n = len(swings)
    for i in range(n):
        for j in range(i + min_touches - 1, n):
            touches = swings[i:j + 1]
            s1, sn = touches[0], touches[-1]
            if sn["index"] - s1["index"] < min_length:
                continue
            if not _prices_ordered(kind, touches, tick):
                continue
            if not _structure_holds(kind, touches, highs, lows, tick):
                continue
            atr = atr_at(highs, lows, closes, sn["index"], period=atr_period)
            tol = atr_mult * atr
            if not _on_line(kind, touches, tol, tick):
                continue
            out.append(_pack(kind, touches, tol, atr, atr_mult, highs, lows, times, tick))
    return out


def trendline_liquidity(candles, tick=None, min_touches=3,
                        atr_mult=0.5, atr_period=14, min_length=15):
    """Returns trendline-liquidity dicts sorted by (sn_index, kind, s1_index).

    Each dict: kind ('bear'|'bull'), touches (S1..Sn), s1_*/sn_*/n_touches, length
    (Sn.index - S1.index), tolerance (absolute price = atr_mult * atr), atr, atr_mult,
    line ({x1,y1,xn,yn} in bar-index/price), taken_index/taken_time (None if S1 has not
    been traded beyond in the series — i.e. the target is still resting).
    """
    if min_touches < 2:
        raise ValueError("min_touches must be >= 2")
    if min_length < 1:
        raise ValueError("min_length must be >= 1")
    if atr_mult < 0:
        raise ValueError("atr_mult must be >= 0")
    if atr_period < 1:
        raise ValueError("atr_period must be >= 1")
    hl, highs, lows, closes, times = _ohlc(candles)
    bears = _detect_side("bear", swing_lows(hl, tick=tick), highs, lows, closes, times,
                         min_touches, atr_mult, atr_period, min_length, tick)
    bulls = _detect_side("bull", swing_highs(hl, tick=tick), highs, lows, closes, times,
                         min_touches, atr_mult, atr_period, min_length, tick)
    out = bears + bulls
    out.sort(key=lambda r: (r["sn_index"], 0 if r["kind"] == "bear" else 1, r["s1_index"]))
    return out


def unraided_trendline_liquidity(candles, at_index, tick=None, min_touches=3,
                                 atr_mult=0.5, atr_period=14, min_length=15):
    """Lines whose Sn is confirmed by `at_index` and whose S1 is still unraided as of that bar.

    Detection runs on candles[0 .. at_index] inclusive, so only swings confirmed by then
    can form a line, and `taken_index is None` means price has not traded beyond S1 through
    `at_index`. Useful for selecting a resting S1 as a take-profit target at a given bar
    (for example an entry bar).
    """
    if at_index < 0:
        return []
    subset = list(candles)[: at_index + 1]
    return [
        r for r in trendline_liquidity(
            subset, tick=tick, min_touches=min_touches,
            atr_mult=atr_mult, atr_period=atr_period, min_length=min_length,
        )
        if r["taken_index"] is None
    ]


def line_price_at(line, x):
    """Price of a stored `line` dict at bar index x (helper for drawing)."""
    return _line_price(line["x1"], line["y1"], line["xn"], line["yn"], x)
