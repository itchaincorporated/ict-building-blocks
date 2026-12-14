"""Breaker block detection, per the definition page.

Definition (see definitions/breaker-block.md). Bullish case; bearish is the mirror.
  Levels, sweep, ETH/RTH:  exactly as the 2016 order block (order_block_2016.py): last 3 monthly, 12 weekly and
                           20 daily completed candles, a wick strictly beyond a resting level, first ETH sweep and
                           first RTH sweep marked. A sweep of an old low can make a bullish breaker, of an old high
                           a bearish one. The sweeping candle is candle 0.
  Breaker swing:           the most recent confirmed swing HIGH (bearish: swing LOW) on the chart's timeframe,
                           before the sweeping candle, whose candle opens at or after the end of the swept level's
                           source candle. Confirmed using only candles before the sweeping candle
                           (confirmed_index < sweeping candle).
  Breaker candle:          the candle at that swing, whatever its close (up, down or doji); no colour requirement
                           (trader's choice). No step back to an earlier swing.
  Zone:                    the candle's whole range (low to high). Mean threshold = midpoint.
  Confirmation:            a fair value gap in the breaker's direction whose zone contains the breaker candle's
                           high (bullish) or low (bearish), edge included; the zone includes any volume-imbalance extension (trader's choice; replaces the close-beyond rule). Candle 1 of the gap may be
                           the sweeping candle, not an earlier one. Candle 3 must be within `max_confirm` (default 60, the trader's choice)
                           candles of the sweeping candle (candle 0). Candle 2 or candle 3 must
                           also trade strictly back beyond every level swept by the sweeping candle (bullish: high above
                           the highest swept low; bearish: low below the lowest swept high). The earliest
                           qualifying gap (by candle 3) confirms; its candle 3 is the confirming candle.
Not part of the definition: retest, freshness, invalidation by a new low/high, the expected draw on liquidity, stops,
entries, orders. The 60 (max_confirm) is a discretionary choice by the trader, not an ICT number.
Time gaps: the fair value gaps use fair_value_gap.py's time-gap rule (a gap across the 17:00-18:00 ET daily break
is allowed, the weekend is not). Pass `step` (seconds per candle); if omitted it is inferred as the most common
spacing between consecutive candles; step >= 86400 means no time-gap check.

Candles are (time, open, high, low, close) with `time` the candle's open time in unix seconds UTC. HTF candles and
`prior_bars` are as in order_block_2016.py.
"""
from __future__ import annotations
from . import order_block_2016 as N
from .swing_points import swing_highs, swing_lows
from .fair_value_gap import fair_value_gaps

DEFAULT_MAX_CONFIRM = 60  # the trader's choice, not an ICT number


def sweeps(candles, htf, tick=None, prior_bars=()):
    """{(sweeping candle index, kind): [levels]} using the 2016 level, sweep and ETH/RTH rules.
    kind is 'bull' for a swept low and 'bear' for a swept high. Each level has `src_end` too."""
    cs = [tuple(c[:5]) for c in candles]
    p = len(prior_bars)
    bars = [(b[0], b[1], b[2]) for b in prior_bars] + [(c[0], c[2], c[3]) for c in cs]
    eth = [N.is_eth(b[0]) for b in bars]
    times = [b[0] for b in bars]
    k = lambda x: N._k(x, tick)
    out = {}
    for tf, lst in htf.items():
        ends = N._ends(lst)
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
                for j in N.two_sweeps(idx, eth):
                    if j < p:
                        continue
                    s = j - p
                    done = [x for x in range(len(lst)) if ends[x] is not None and ends[x] <= cs[s][0]]
                    if i not in done[-N.LOOKBACK[tf]:]:
                        continue
                    kind = "bull" if side == "low" else "bear"
                    out.setdefault((s, kind), []).append(
                        dict(side=side, price=price, tf=tf, src_time=hc["time"], src_end=ends[i]))
    return out


def breakers(candles, htf, tick=None, max_confirm=DEFAULT_MAX_CONFIRM, prior_bars=(), step=None):
    """Returns (blocks, unconfirmed). Each record: dict(kind, sweep, candle, bottom, top, mean_threshold, confirm,
    gap, session ('ETH'|'RTH'), levels). `unconfirmed` lists breaker candidates (right swing) with no
    qualifying gap in time (confirm None). Indices refer to `candles`."""
    cs = [tuple(c[:5]) for c in candles]
    n = len(cs)
    p = len(prior_bars)
    k = lambda x: N._k(x, tick)
    swings_in = [(c[0], c[2], c[3]) for c in cs]
    sh, sl = swing_highs(swings_in, tick), swing_lows(swings_in, tick)
    if step is None and n > 1:
        diffs = [cs[i + 1][0] - cs[i][0] for i in range(n - 1)]
        step = max(set(diffs), key=diffs.count)
    gaps = sorted(fair_value_gaps([(c[0], c[1], c[2], c[3], c[4]) for c in cs], tick=tick, step=step), key=lambda g: g["index"])
    blocks, unconfirmed = [], []
    for (s, kind), lvls in sorted(sweeps(cs, htf, tick, prior_bars).items()):
        sw = sh if kind == "bull" else sl
        found = {}
        for lv in lvls:
            cand = [w for w in sw if w["confirmed_index"] < s and cs[w["index"]][0] >= lv["src_end"]]
            if cand:
                w = max(cand, key=lambda w: w["index"])
                found.setdefault(w["index"], []).append(lv)
        for bi, lv2 in sorted(found.items()):
            hi, lo = cs[bi][2], cs[bi][3]
            conf = gap = None
            # gap candle 2 or candle 3 must also trade back strictly beyond every swept level
            bar = k(max(l["price"] for l in lvls)) if kind == "bull" else k(min(l["price"] for l in lvls))
            back = (lambda j: k(cs[j][2]) > bar) if kind == "bull" else (lambda j: k(cs[j][3]) < bar)
            for g in gaps:
                if g["kind"] != kind:
                    continue
                c1, c2, c3 = g["index"] - 1, g["index"], g["index"] + 1
                if c1 < s or c3 > s + max_confirm or c3 >= n:
                    continue
                lvl = k(hi) if kind == "bull" else k(lo)   # the gap's zone must contain the breaker high (bear: low)
                if k(g["bottom"]) <= lvl <= k(g["top"]) and (back(c2) or back(c3)):
                    conf, gap = c3, g
                    break
            rec = dict(kind=kind, sweep=s, candle=bi, bottom=lo, top=hi, mean_threshold=(lo + hi) / 2,
                       confirm=conf, gap=gap, session="ETH" if N.is_eth(cs[s][0]) else "RTH", levels=lv2)
            (blocks if conf is not None else unconfirmed).append(rec)
    return blocks, unconfirmed
