"""2016 order block detection, per the definition page.

Definition (see definitions/order-block-2016.md). Bullish case; bearish is the mirror.
  Levels:   every high and low of the last 3 monthly, 12 weekly and 20 daily COMPLETED candles as of the sweeping
            candle (the CME session is the daily candle, 18:00-17:00 ET). A level counts while it is resting.
  Sweep:    a wick on the chart's timeframe strictly beyond the level (low below an old low, high above an old high).
            A level can be marked twice: the first sweep by a candle that opens in ETH (18:00-09:30 ET) does NOT
            consume it for regular hours; the first sweep by a candle that opens in RTH (09:30-17:00 ET) is marked
            too and consumes it. Only the first ETH sweep (if before the first RTH sweep) and the first RTH sweep
            are marked.
  Candidate: the last run of down-close candles (bullish) / up-close candles (bearish) strictly BEFORE the
            sweeping candle. A doji (close == open) ends a run, a single candle can be a run, the run need not be
            adjacent to the sweeping candle. On a weekly or monthly chart the order block is a single candle
            (`single_candle=True`), on daily and lower it is the whole run.
  Pick:     several candidates -> lowest low (bullish) / highest high (bearish); tie -> larger body.
  Zone:     bodies only. Bullish [lowest close, highest open]; bearish [lowest open, highest close].
            Mean threshold = midpoint.
  Confirm:  a later candle's wick trades beyond the run's high (bullish) / low (bearish), within `max_confirm`
            (default 10) candles counted from the sweeping candle (sweeping candle = candle 0, so 1..10). The same
            candle must also trade strictly back beyond every swept level (bullish: high above the highest swept
            low; bearish: low below the lowest swept high). A touch does not count.
Not part of the definition: imbalance, structure shift, freshness, stops, entries, orders.

Candles are (time, open, high, low, close) with `time` the candle's open time in unix seconds UTC.
HTF candles are dicts with `time` (open), `high`, `low`; the `end` key (open time of the next candle) is optional
and taken from the next candle's `time` when absent. A candle without an end is still forming and is not a level.
`prior_bars` (optional, (time, high, low)) lets finer bars from before `candles` start answer "was this level
already taken out". Exact when they are higher-timeframe aggregates of the same data (their high/low equal the
extremes of the finer bars).
"""
from __future__ import annotations
import datetime as _dt
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
LOOKBACK = {"M": 3, "W": 12, "D": 20}


def _k(p, tick):
    return round(p / tick) if tick else p


def is_eth(ts):
    """True if a candle opening at unix time `ts` opens in the electronic window 18:00-09:30 ET."""
    d = _dt.datetime.fromtimestamp(ts, ET)
    m = d.hour * 60 + d.minute
    return m >= 18 * 60 or m < 9 * 60 + 30


def _ends(lst):
    return [x.get("end") if x.get("end") is not None else (lst[i + 1]["time"] if i + 1 < len(lst) else None)
            for i, x in enumerate(lst)]


def htf_levels(htf, t, tick=None):
    """HTF levels as of candle open time t: for each of M, W, D the last N completed candles (end <= t).
    Returns list of dict(side 'high'|'low', price, tf, src_time, src_end)."""
    out = []
    for tf, lst in htf.items():
        ends = _ends(lst)
        done = [i for i in range(len(lst)) if ends[i] is not None and ends[i] <= t]
        for i in done[-LOOKBACK[tf]:]:
            for side, key in (("high", "high"), ("low", "low")):
                out.append(dict(side=side, price=lst[i][key], tf=tf, src_time=lst[i]["time"], src_end=ends[i]))
    return out


def two_sweeps(beyond_idx, eth):
    """beyond_idx: ascending bar indices that trade strictly beyond a level; eth[i] says if bar i opens in ETH.
    Returns the marked sweeps: the first RTH one, and the first ETH one if it comes before it."""
    r = next((i for i in beyond_idx if not eth[i]), None)
    e = next((i for i in beyond_idx if eth[i] and (r is None or i < r)), None)
    return [x for x in (e, r) if x is not None]


def _is_kind(cs, i, kind, tick):
    o, c = cs[i][1], cs[i][4]
    return _k(c, tick) < _k(o, tick) if kind == "bull" else _k(c, tick) > _k(o, tick)


def last_run_before(cs, s, kind, tick=None, single_candle=False):
    """(first, last) candle indices of the last same-direction run strictly before s, or None."""
    b = s - 1
    while b >= 0 and not _is_kind(cs, b, kind, tick):
        b -= 1
    if b < 0:
        return None
    a = b
    while not single_candle and a - 1 >= 0 and _is_kind(cs, a - 1, kind, tick):
        a -= 1
    return a, b


def zone(cs, a, b, kind):
    r = cs[a:b + 1]
    if kind == "bull":
        return min(x[4] for x in r), max(x[1] for x in r)
    return min(x[1] for x in r), max(x[4] for x in r)


def pick(cands, kind):
    """cands: dicts with a, b, bottom, top, low, high. Lowest low (bullish) / highest high (bearish);
    tie -> larger body."""
    if kind == "bull":
        return min(cands, key=lambda c: (c["low"], -(c["top"] - c["bottom"])))
    return min(cands, key=lambda c: (-c["high"], -(c["top"] - c["bottom"])))


def order_blocks_2016(candles, htf, tick=None, max_confirm=10, single_candle=False, prior_bars=()):
    """Returns (blocks, unconfirmed). Each block: dict(kind, sweep, run_start, run_end, bottom, top,
    mean_threshold, run_high, run_low, confirm, session ('ETH'|'RTH'), levels). `unconfirmed` lists the sweeps
    that found a candidate but never confirmed (same keys, confirm None). Indices refer to `candles`."""
    cs = [tuple(c[:5]) for c in candles]
    n = len(cs)
    p = len(prior_bars)
    bars = [(b[0], b[1], b[2]) for b in prior_bars] + [(c[0], c[2], c[3]) for c in cs]   # (time, high, low)
    eth = [is_eth(b[0]) for b in bars]
    times = [b[0] for b in bars]
    k = lambda x: _k(x, tick)
    swept = {}   # sweeping candle index (in candles) -> {'bull': [levels], 'bear': [levels]}
    # candidate levels: any HTF candle that is a level at some candle in the window; test per sweep event
    for tf, lst in htf.items():
        ends = _ends(lst)
        for i, hc in enumerate(lst):
            if ends[i] is None:
                continue
            start = next((j for j, t in enumerate(times) if t >= ends[i]), None)
            if start is None:
                continue
            for side in ("high", "low"):
                price = hc[side]
                idx = [j for j in range(start, len(bars))
                       if (k(bars[j][1]) > k(price) if side == "high" else k(bars[j][2]) < k(price))]
                for j in two_sweeps(idx, eth):
                    if j < p:
                        continue
                    s = j - p
                    # still one of the last N completed candles of its timeframe as of the sweeping candle?
                    done = [x for x in range(len(lst)) if ends[x] is not None and ends[x] <= cs[s][0]]
                    if i not in done[-LOOKBACK[tf]:]:
                        continue
                    kind = "bull" if side == "low" else "bear"
                    swept.setdefault(s, {"bull": [], "bear": []})[kind].append(
                        dict(side=side, price=price, tf=tf, src_time=hc["time"]))
    blocks, unconfirmed = [], []
    for s in sorted(swept):
        for kind in ("bull", "bear"):
            lvls = swept[s][kind]
            if not lvls:
                continue
            ab = last_run_before(cs, s, kind, tick, single_candle)
            if ab is None:
                continue
            a, b = ab
            bottom, top = zone(cs, a, b, kind)
            run = cs[a:b + 1]
            cand = dict(a=a, b=b, bottom=bottom, top=top, low=min(x[3] for x in run), high=max(x[2] for x in run))
            c = pick([cand], kind)      # one run per sweeping candle; pick keeps the rule explicit
            conf = None
            # the confirming candle must also trade back strictly beyond every swept level (same candle)
            bar = k(max(l["price"] for l in lvls)) if kind == "bull" else k(min(l["price"] for l in lvls))
            for j in range(s + 1, min(s + max_confirm, n - 1) + 1):
                if kind == "bull" and k(cs[j][2]) > k(c["high"]) and k(cs[j][2]) > bar:
                    conf = j
                    break
                if kind == "bear" and k(cs[j][3]) < k(c["low"]) and k(cs[j][3]) < bar:
                    conf = j
                    break
            rec = dict(kind=kind, sweep=s, run_start=c["a"], run_end=c["b"], bottom=c["bottom"], top=c["top"],
                       mean_threshold=(c["bottom"] + c["top"]) / 2, run_high=c["high"], run_low=c["low"],
                       confirm=conf, session="ETH" if eth[s + p] else "RTH", levels=lvls)
            (blocks if conf is not None else unconfirmed).append(rec)
    return blocks, unconfirmed
