"""Draw on liquidity (DOL), per the definition page (see definitions/draw-on-liquidity.md).

For each CME trading day (18:00 ET of the previous calendar day to 17:00 ET) the function returns, as of the
previous day's CME close (17:00 ET): the terminal draw candidates above and below price (each with distance,
the nearer one flagged likely_first) and the ladder of intermediate draws, each with price/zone, type, timeframe,
execution timeframe, reached flag and reached time. It does not set or use a bias.

Pure reference code: lists and dicts in, lists and dicts out. No orders, no trading actions.

DISCRETIONARY PARAMETERS (the trader's choice, not ICT recommendations): ADR over 30 trading days, the opening prices used.
"""
from __future__ import annotations
import bisect, datetime as _dt, os, sys
from zoneinfo import ZoneInfo
from .swing_points import swing_highs, swing_lows
from .fair_value_gap import fair_value_gaps
from . import liquidity as L

ET = ZoneInfo("America/New_York")
EXECUTION_FOR_DRAW = {"M": "D", "W": "4h", "D": "1h", "4h": "15m", "1h": "5m", "15m": "1m"}   # draw TF -> execution TF
TF_SECONDS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400}
ADR_DAYS = 30            # trader's choice


# Trader's choice: an unfilled FVG counts as a draw only for 60 trading days (daily candles) after it forms.
FVG_MAX_DAYS = 60

def _k(p, tick):
    return round(p / tick) if tick else p


def _ohlc(rows):
    """dicts or tuples (time, open, high, low, close) -> list of dicts."""
    out = []
    for r in rows:
        if isinstance(r, dict):
            out.append(dict(time=r["time"], open=r.get("open"), high=r["high"], low=r["low"], close=r.get("close")))
        else:
            out.append(dict(time=r[0], open=r[1], high=r[2], low=r[3], close=r[4]))
    return out


def _ends(cs, step_last):
    return [cs[i + 1]["time"] if i + 1 < len(cs) else cs[i]["time"] + step_last for i in range(len(cs))]


def _untaken(daily, a, T, side, price, tick):
    """No daily candle with index in [a, T) traded strictly beyond price."""
    p = _k(price, tick)
    return not any((_k(d["high"], tick) > p) if side == "high" else (_k(d["low"], tick) < p) for d in daily[a:T])


def terminal_candidates(daily, weekly, monthly, T, tick=None):
    """Untaken previous day/week/month highs and lows and older untaken daily/weekly swing highs/lows, as known at
    the start of day T. draw_on_liquidity uses all but the daily swings as terminal draws; daily swings
    are intermediate only."""
    t0 = daily[T]["time"] if T < len(daily) else daily[T - 1]["time"] + 86400
    dt_ = [d["time"] for d in daily]
    out = []
    for g, cs in (("W", weekly), ("M", monthly)):
        ce = _ends(cs, 10 ** 9)
        done = [k for k in range(len(cs)) if ce[k] <= t0]
        if done:
            k = done[-1]
            a = bisect.bisect_left(dt_, ce[k])
            for side in ("high", "low"):
                if _untaken(daily, a, T, side, cs[k][side], tick):
                    out.append(dict(price=cs[k][side], side=side, type="previous %s %s" % ({"W": "week", "M": "month"}[g], side),
                                    timeframe=g, time=cs[k]["time"]))
    for side in ("high", "low"):
        out.append(dict(price=daily[T - 1][side], side=side, type="previous day %s" % side, timeframe="D", time=daily[T - 1]["time"]))
    ch = [(d["time"], d["high"], d["low"]) for d in daily[:T]]
    for side, fn in (("high", swing_highs), ("low", swing_lows)):
        for s in fn(ch, tick):
            if s["confirmed_index"] <= T - 1 and _untaken(daily, s["index"] + 1, T, side, s["price"], tick):
                out.append(dict(price=s["price"], side=side, type="daily swing %s" % side, timeframe="D", time=s["time"]))
    wdone = [w for w in weekly if w["time"] < t0]
    we = _ends(wdone, 10 ** 9)
    wdone = [w for k, w in enumerate(wdone) if we[k] <= t0]
    chw = [(w["time"], w["high"], w["low"]) for w in wdone]
    for side, fn in (("high", swing_highs), ("low", swing_lows)):
        for s in fn(chw, tick):
            later_w = wdone[s["index"] + 1:]
            p = _k(s["price"], tick)
            hit = any((_k(w["high"], tick) > p) if side == "high" else (_k(w["low"], tick) < p) for w in later_w)
            a = bisect.bisect_left(dt_, (we[len(wdone) - 1] if wdone else t0))
            if not hit and _untaken(daily, a, T, side, s["price"], tick):
                out.append(dict(price=s["price"], side=side, type="weekly swing %s" % side, timeframe="W", time=s["time"]))
    for c in out:
        c["kind"] = "level"
        c["execution_tf"] = EXECUTION_FOR_DRAW[c["timeframe"]]
    return out


def _reach(c, cs, start, end, tick):
    """First chart candle opening in [start, end) that reaches candidate c (decision 3)."""
    for x in cs:
        if x["time"] < start:
            continue
        if x["time"] >= end:
            break
        h, l = _k(x["high"], tick), _k(x["low"], tick)
        if c["kind"] == "level":
            p = _k(c["price"], tick)
            if (h > p) if c["side"] == "high" else (l < p):
                return x["time"]
        elif c["kind"] == "open":
            p = _k(c["price"], tick)
            if l <= p <= h:
                return x["time"]
        else:  # zone: first trade into it (strictly inside the far side of its near edge)
            lo, hi = _k(c["bottom"], tick), _k(c["top"], tick)
            if (h > lo) if c["side"] == "high" else (l < hi):
                return x["time"]
    return None


def _near(c):
    """Price that must be reached first: the near edge of a zone, the level otherwise."""
    if c["kind"] == "zone":
        return c["bottom"] if c["side"] == "high" else c["top"]
    return c["price"]


def draw_on_liquidity(candles, tf, daily, weekly, monthly, tick=None, prior_bars=(), first_day=None, last_day=None,
                      adr_days=ADR_DAYS):
    """candles: chart (execution) candles (time, open, high, low, close), intraday tf in TF_SECONDS.
    daily/weekly/monthly: CME candles (dicts or tuples time, open, high, low, close) stamped at their 18:00 ET open.
    prior_bars: earlier intraday (time, high, low) bars passed to liquidity as its prior bars. first_day/last_day: datetime.date limits (CME trading-day dates, the 17:00 close date).
    Returns one dict per trading day covered by the chart candles."""
    if tf not in TF_SECONDS:
        raise ValueError("chart timeframe must be intraday: %s" % list(TF_SECONDS))
    cs, D, W, M = _ohlc(candles), _ohlc(daily), _ohlc(weekly), _ohlc(monthly)
    step = TF_SECONDS[tf]
    htf = {g: [dict(time=c["time"], high=c["high"], low=c["low"]) for c in s] for g, s in (("D", D), ("W", W), ("M", M))}
    chart = [(c["time"], c["open"], c["high"], c["low"], c["close"]) for c in cs]
    prior = [b for b in prior_bars if not cs or b[0] < cs[0]["time"]]
    fvgs = fair_value_gaps(chart, tick=tick, step=step,
                           max_after=FVG_MAX_DAYS * 86400 // step + 1)  # covers 60 trading days of candles on this TF
    ct = [c["time"] for c in cs]
    days = []
    for T in range(1, len(D)):
        t0 = D[T]["time"]
        t1 = D[T + 1]["time"] if T + 1 < len(D) else t0 + 23 * 3600
        tclose = _dt.datetime.fromtimestamp(t0, ET).date() + _dt.timedelta(days=1)   # 18:00 ET open -> next date
        if not cs or t0 <= cs[0]["time"] or t0 > cs[-1]["time"]:
            continue
        if (first_day and tclose < first_day) or (last_day and tclose > last_day):
            continue
        i_ref = bisect.bisect_left(ct, t0) - 1
        ref = cs[i_ref]["close"] if i_ref >= 0 and cs[i_ref]["time"] >= t0 - 86400 else D[T - 1]["close"]
        rng_days = D[max(0, T - adr_days):T]
        adr = sum(d["high"] - d["low"] for d in rng_days) / len(rng_days)
        # terminal draws (decisions 2, 6, 7): nearest untaken PDH/PDL, weekly or monthly level on each side
        terms = terminal_candidates(D, W, M, T, tick)
        terminals = {}
        for side in ("high", "low"):
            ok = [c for c in terms if (c["timeframe"] in ("W", "M") or c["type"].startswith("previous day")) and c["side"] == side and ((c["price"] > ref) if side == "high" else (c["price"] < ref))]
            if not ok:
                terminals[side] = None
                continue
            best = min(abs(c["price"] - ref) for c in ok)
            same = [c for c in ok if abs(c["price"] - ref) == best]
            t = dict(same[0])
            t["also"] = [c["type"] for c in same[1:]]
            t["distance"] = best
            t["reached_time"] = _reach(t, cs, t0, t1, tick)
            t["reached"] = t["reached_time"] is not None
            terminals[side] = t
        up, dn = terminals["high"], terminals["low"]
        for t in (up, dn):
            if t:
                t["likely_first"] = False
        if up and dn:
            if up["distance"] != dn["distance"]:
                (up if up["distance"] < dn["distance"] else dn)["likely_first"] = True   # the nearer of the two
        elif up or dn:
            (up or dn)["likely_first"] = True   # only one side has a terminal draw
        # intermediate candidates (decisions 1, 2, 4, 5)
        cands = []
        # as of the previous close: truncate liquidity at t0 so later expiry, sweeps, or cluster
        # replacement cannot drop levels that were still resting then
        for l in L.resting_at(chart, t0, tf=tf, htf=htf, tick=tick, prior_bars=prior):
            tfl = l.get("orderflow_tf") or (l["group"] if l["group"] in ("D", "W", "M") else tf)
            cands.append(dict(kind="level", price=l["price"], side=l["side"], timeframe=tfl,
                              type="%s %s" % ({"D": "daily candle", "W": "weekly candle", "M": "monthly candle"}.get(l["label"], l["label"]), l["side"]) if l["source"] != "session" else l["tag"],
                              source=l["source"], exists_from=l["exists_from"]))
        for c in terms:
            if c["type"].startswith(("daily swing", "weekly swing")):
                cands.append(dict(c, exists_from=t0))
        cutoff = D[max(0, T - FVG_MAX_DAYS)]["time"]
        for g in fvgs:
            if g["confirmed_time"] + step > t0:
                continue
            if g["confirmed_time"] < cutoff:
                continue  # older than FVG_MAX_DAYS trading days: no longer a draw
            fi = g["first_wick_in"]
            if fi and fi["time"] < t0:
                continue
            side = "high" if g["bottom"] > ref else ("low" if g["top"] < ref else None)
            if side:
                cands.append(dict(kind="zone", bottom=g["bottom"], top=g["top"], price=(g["bottom"] + g["top"]) / 2,
                                  side=side, timeframe=tf, type="%s FVG%s" % (g["kind"], "+VI" if g["vi_12"] or g["vi_23"] else ""),
                                  exists_from=g["confirmed_time"] + step))
        # opening gaps: new-day gap of day T and the new-week gap of its week (previous close -> open)
        gaps = [("NDOG", D[T - 1]["close"], D[T]["open"], t0)]
        wi = bisect.bisect_right([w["time"] for w in W], t0) - 1
        if wi >= 1:
            dprev = [d for d in D[:T] if d["time"] < W[wi]["time"]]
            if dprev:
                gaps.append(("NWOG", dprev[-1]["close"], W[wi]["open"], W[wi]["time"]))
        for name, pc, op, ft in gaps:
            lo, hi = min(pc, op), max(pc, op)
            if _k(lo, tick) == _k(hi, tick):
                continue
            i0 = bisect.bisect_left(ct, ft)
            if any(_k(c["high"], tick) > _k(lo, tick) and _k(c["low"], tick) < _k(hi, tick) for c in cs[i0 + 1:bisect.bisect_left(ct, t0)]):
                continue   # already traded into before day T
            cands.append(dict(kind="zone", bottom=lo, top=hi, price=(lo + hi) / 2, side="high" if lo > ref else ("low" if hi < ref else "inside"),
                              timeframe=tf, type=name, exists_from=ft))
        # opening prices of day T: midnight open and 9:30 open (exist once that candle has closed)
        dd = tclose
        for name, hh, mm in (("midnight open", 0, 0), ("09:30 open", 9, 30)):
            ts = int(_dt.datetime(dd.year, dd.month, dd.day, hh, mm, tzinfo=ET).timestamp())
            i = bisect.bisect_left(ct, ts)
            if i < len(cs) and cs[i]["time"] == ts:
                cands.append(dict(kind="open", price=cs[i]["open"], side=None, timeframe=tf, type=name,
                                  exists_from=ts + step))
        ladder = []
        for c in cands:
            term = terminals.get(c["side"]) if c["side"] in ("high", "low") else None
            if term and c["kind"] == "level" and _k(c["price"], tick) == _k(term["price"], tick):
                continue
            r = ref   # opening prices too: their open price vs the current price
            if c["kind"] == "open":
                c["side"] = "high" if c["price"] > r else ("low" if c["price"] < r else "at")
            if c["side"] in ("inside", "at") or (c["kind"] == "level" and ((c["price"] <= r) if c["side"] == "high" else (c["price"] >= r))):
                continue                          # price is at it already: nothing to draw to
            dist = abs(_near(c) - r)
            if dist > adr:
                continue                          # decision 5: not reachable within one ADR
            term = terminals.get(c["side"])
            if term and ((_near(c) >= term["price"]) if c["side"] == "high" else (_near(c) <= term["price"])):
                continue                          # not on the way: at or beyond that side's terminal draw
            c["distance"] = dist
            c["execution_tf"] = EXECUTION_FOR_DRAW.get(c["timeframe"])
            start, end = max(t0, c["exists_from"]), t1
            if c["type"] == "midnight open":   # marked on ETH, swept only by an RTH touch (09:30-16:00 ET)
                start = max(start, int(_dt.datetime(dd.year, dd.month, dd.day, 9, 30, tzinfo=ET).timestamp()))
                end = min(end, int(_dt.datetime(dd.year, dd.month, dd.day, 16, 0, tzinfo=ET).timestamp()))
            c["reached_time"] = _reach(c, cs, start, end, tick)
            c["reached"] = c["reached_time"] is not None
            ladder.append(c)
        ladder.sort(key=lambda c: c["distance"])
        days.append(dict(date=tclose, start=t0, end=t1, computed_at=t0 - 3600, reference_price=ref,
                         adr=adr, adr_days_used=len(rng_days),
                         terminal_above=up, terminal_below=dn, intermediates=ladder))
    return days
