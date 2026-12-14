"""Fair value gap (FVG) detection, per the definition page.

Definition (see definitions/fair-value-gap.md):
  Work on one timeframe's candles at a time. Take three consecutive candles 1, 2, 3.
  Bullish FVG: low of candle 3 is STRICTLY above high of candle 1. Zone = [high1, low3].
  Bearish FVG: high of candle 3 is STRICTLY below low of candle 1. Zone = [high3, low1].
  An exact tie (low3 == high1, or high3 == low1) is NOT a gap. No minimum size.
  Timestamp = candle 2. Exists once candle 3 has closed. Midpoint = (bottom + top) / 2.

The code does NOT pick a fill rule. For each gap it reports three separate events,
all measured from candle 4 onward (candle 3 cannot reach into its own gap):
  first_wick_in   first candle whose wick enters the zone
  wick_through    first candle whose wick reaches the far edge of the zone
  close_through   first candle whose CLOSE is beyond the far edge of the zone
Search cap (60 is the trader's choice): the events are looked for only in the
`max_after` candles after candle 3 (default 60, i.e. candles 4..63); an event not seen by then stays None.
The scan stops earlier once all three events are found. max_after=None means no cap.
and `unfilled_slice(...)` gives the part of the zone still unfilled at a chosen candle,
by wick or by close (the caller chooses).

Time gaps, below the daily only (trader's choice;: pass `step` (seconds per candle,
e.g. 60). Two neighbouring candles are joined if they are exactly `step` apart, OR if the only missing time
between them lies inside the CME daily break of one calendar day (17:00-18:00 ET): a gap across the daily
break IS an FVG. Any other time gap, including the weekend (Friday close to Sunday open) or missing bars
outside the daily break, is NOT an FVG and those three candles are skipped. On daily and higher
(`step` >= 86400, or step=None) there is no time-gap check.

Extension by a volume imbalance (trader's choice): a volume imbalance (volume_imbalance.py) in the FVG's
direction between candles 1-2 or candles 2-3 extends the zone to the combined span of the wick gap and the
VI(s): for a bullish FVG a 1-2 VI can lower the bottom to the top of candle 1's body and a 2-3 VI can raise the
top to the bottom of candle 3's body, even when the VI does not touch the wick gap (bearish: mirror). An
opposite-direction VI does nothing, and a VI alone never creates an FVG. `bottom`/`top`/`mid` and all fill
events and `unfilled_slice` use the combined zone; the wick-only edges are kept as `core_bottom`/`core_top`/
`core_mid`, and the extending VIs as `vi_12`/`vi_23` (None if none). The extension needs the open: pass
(time, open, high, low, close) tuples or dicts with "open". With (time, high, low, close) tuples, or dicts
without "open", there is no extension (older callers are unchanged).

Candles are dicts or tuples: (time, high, low, close) or (time, open, high, low, close). Pass `tick` (e.g.
0.25) to compare prices on the tick grid so float noise cannot create or hide a gap.
"""
from __future__ import annotations
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from .volume_imbalance import volume_imbalances, DAILY

ET = ZoneInfo("America/New_York")


def joined(ta, tb, step):
    """True if the candle opening at `tb` follows the candle opening at `ta` with no time gap other than the
    CME daily break (17:00-18:00 ET, same calendar day). Times are unix seconds; `step` is seconds per candle."""
    if tb - ta == step:
        return True
    hole_a = datetime.fromtimestamp(ta + step, timezone.utc).astimezone(ET)   # end of candle a
    hole_b = datetime.fromtimestamp(tb, timezone.utc).astimezone(ET)          # open of candle b
    if hole_b <= hole_a or hole_a.date() != hole_b.date():
        return False   # overlap, or a gap across days (weekend, holiday)
    lo = hole_a.replace(hour=17, minute=0, second=0, microsecond=0)
    hi = hole_a.replace(hour=18, minute=0, second=0, microsecond=0)
    return lo <= hole_a and hole_b <= hi


def _k(p, tick):
    return round(p / tick) if tick else p


def _norm_o(candles):
    """(time, open or None, high, low, close) for each candle; the open is None when not given."""
    out = []
    for c in candles:
        if isinstance(c, dict):
            out.append((c["time"], c.get("open"), c["high"], c["low"], c["close"]))
        elif len(c) >= 5:
            out.append((c[0], c[1], c[2], c[3], c[4]))
        else:
            out.append((c[0], None, c[1], c[2], c[3]))
    return out


def _norm(candles):
    return [(t, h, l, c) for t, _, h, l, c in _norm_o(candles)]


def fair_value_gaps(candles, tick=None, step=None, max_after=60):
    co = _norm_o(candles)
    cs = [(t, h, l, c) for t, _, h, l, c in co]
    vis = {}
    if co and all(x[1] is not None for x in co):
        vis = {v["index"]: v for v in volume_imbalances([(t, o, h, l, c) for t, o, h, l, c in co], tick=tick, step=step)}
    res = []
    for i in range(len(cs) - 2):
        t1, h1, l1, _ = cs[i]
        t2 = cs[i + 1][0]
        t3, h3, l3, _ = cs[i + 2]
        if step is not None and step < DAILY and not (joined(t1, t2, step) and joined(t2, t3, step)):
            continue  # intraday only: a time gap other than the 17:00-18:00 ET daily break: not an FVG
        if _k(l3, tick) > _k(h1, tick):
            kind, bot, top = "bull", h1, l3
        elif _k(h3, tick) < _k(l1, tick):
            kind, bot, top = "bear", h3, l1
        else:
            continue
        cbot, ctop = bot, top
        v12 = vis.get(i + 1) if vis.get(i + 1, {}).get("kind") == kind else None   # VI between candles 1 and 2
        v23 = vis.get(i + 2) if vis.get(i + 2, {}).get("kind") == kind else None   # VI between candles 2 and 3
        for v in (v12, v23):
            if v is not None:
                bot, top = min(bot, v["bottom"]), max(top, v["top"])
        g = {"kind": kind, "time": t2, "index": i + 1, "bottom": bot, "top": top,
             "mid": (bot + top) / 2, "core_bottom": cbot, "core_top": ctop, "core_mid": (cbot + ctop) / 2,
             "vi_12": v12, "vi_23": v23, "confirmed_index": i + 2, "confirmed_time": t3,
             "first_wick_in": None, "wick_through": None, "close_through": None}
        for j in range(i + 3, min(i + 3 + max_after, len(cs)) if max_after is not None else len(cs)):
            _, h, l, c = cs[j]
            if kind == "bull":
                wick_in, wick_thru, close_thru = _k(l, tick) < _k(top, tick), _k(l, tick) <= _k(bot, tick), _k(c, tick) < _k(bot, tick)
            else:
                wick_in, wick_thru, close_thru = _k(h, tick) > _k(bot, tick), _k(h, tick) >= _k(top, tick), _k(c, tick) > _k(top, tick)
            for key, hit in (("first_wick_in", wick_in), ("wick_through", wick_thru), ("close_through", close_thru)):
                if hit and g[key] is None:
                    g[key] = {"index": j, "time": cs[j][0]}
            if g["first_wick_in"] and g["wick_through"] and g["close_through"]:
                break  # all three events found: stop early
        res.append(g)
    return res


def unfilled_slice(gap, candles, as_of_index, by):
    """Part of the gap zone still unfilled after the candle at `as_of_index` has closed.

    by="wick":  the zone shrinks to whatever no wick has reached.
    by="close": the zone shrinks to whatever no candle CLOSE has reached.
    Returns (low, high) of the remaining slice, or None if nothing is left.
    Only candles after candle 3 (index > gap["confirmed_index"]) count.
    """
    if by not in ("wick", "close"):
        raise ValueError('by must be "wick" or "close"')
    cs = _norm(candles)
    bot, top = gap["bottom"], gap["top"]
    for j in range(gap["confirmed_index"] + 1, min(as_of_index, len(cs) - 1) + 1):
        _, h, l, c = cs[j]
        if gap["kind"] == "bull":
            reach = l if by == "wick" else c
            top = min(top, reach)
        else:
            reach = h if by == "wick" else c
            bot = max(bot, reach)
    return (bot, top) if top > bot else None
