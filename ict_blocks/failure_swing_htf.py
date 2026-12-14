"""Failure swing at a higher-timeframe level, per the definition page.

Definition (see definitions/failure-swing-htf.md). Bearish case; bullish is the mirror.
Everything in generalized_failure_swing.py (read forward from A; each later B; the candle
between A and B must not trade strictly beyond A; displacement is an FVG or a merged chain
whose zone contains L, edge included; the confirmation candle is at most 60 candles after A;
zone L..B), plus:
  Level:     A's candle must REACH a resting monthly/weekly/daily level: high >= an old high (bullish: low <= an
             old low) on the tick grid. Trading through or just touching both count (ICT: "It could have been just
             touching it ... It's the same thing and same conditions", [19:53-19:57]). This differs from the
             breaker / 2016 order block, where a touch is not a sweep.
             Levels exactly as order_block_2016.py / breaker.py: last 3 monthly, 12 weekly, 20 daily completed
             candles as of A's candle open, never a level from the same candle (bar opens at/after the level's
             source candle end), and resting = not yet consumed under the ETH/RTH rule (below).
  Midpoint:  B's high must be >= the midpoint of A's high and L (and <= A's high). Bullish: B's low <= midpoint
             of A's low and L (and >= A's low).
Interpretation choices (literal reading), in addition to the generalized page's:
  H1. Resting / consumed (section 3 of the 2016 page applied to a reach): a level is consumed for everything
      after the first RTH candle that trades STRICTLY beyond it; an ETH candle trading strictly beyond it
      consumes it for later ETH candles only. A touch never consumes. So A may be the first strict trade-through
      in its session, or any touch while the level is still resting.
  H2. A is checked on A's own candle (the first candle of a collapsed equal-high run), not on other candles of
      the run.
  H4. The midpoint is not rounded to a tick; B is compared to it directly (a float tolerance of 1e-9 only).
  H3. If A reaches several levels, all are listed in `levels`; one is enough.
`prior_bars` (time, high, low) before the chart, as in order_block_2016.py, let earlier consumption count.
"""
from __future__ import annotations
from . import order_block_2016 as N
from .generalized_failure_swing import failure_swings, DEFAULT_MAX_CONFIRM
from .fair_value_gap import _k


def reached_levels(candles, htf, i, kind, tick=None, prior_bars=()):
    """Resting HTF levels reached by chart candle i. kind 'bear' -> old highs (high >= level),
    'bull' -> old lows (low <= level). Returns list of level dicts (side, price, tf, src_time, src_end)."""
    cs = [tuple(c[:5]) for c in candles]
    p = len(prior_bars)
    bars = [(b[0], b[1], b[2]) for b in prior_bars] + [(c[0], c[2], c[3]) for c in cs]
    j = i + p
    t = bars[j][0]
    k = lambda x: _k(x, tick)
    side = "high" if kind == "bear" else "low"
    out = []
    for lv in N.htf_levels(htf, t, tick):                       # last 3 M / 12 W / 20 D completed as of t
        if lv["side"] != side:
            continue
        price = k(lv["price"])
        reach = k(bars[j][1]) >= price if side == "high" else k(bars[j][2]) <= price
        if not reach:
            continue
        eth_now = N.is_eth(t)
        consumed = False
        for x in range(j):
            if bars[x][0] < lv["src_end"]:
                continue
            thru = k(bars[x][1]) > price if side == "high" else k(bars[x][2]) < price
            if thru and (not N.is_eth(bars[x][0]) or eth_now):     # choice H1
                consumed = True
                break
        if not consumed:
            out.append(lv)
    return out


def failure_swings_htf(candles, htf, tick=None, max_confirm=DEFAULT_MAX_CONFIRM, step=None, prior_bars=()):
    """Returns (confirmed, unconfirmed); records as generalized_failure_swing.failure_swings plus
    levels, midpoint, session ('ETH'|'RTH' of A's candle)."""
    def filt(pat, cs):
        a, l, b = pat["a"]["price"], pat["l"]["price"], pat["b"]["price"]
        mid = (a + l) / 2
        # midpoint may fall between ticks; compare raw prices with a float tolerance (choice H4)
        ok = b >= mid - 1e-9 if pat["kind"] == "bear" else b <= mid + 1e-9
        if not ok:
            return None
        lv = reached_levels(cs, htf, pat["a"]["index"], pat["kind"], tick, prior_bars)
        if not lv:
            return None
        return dict(levels=lv, midpoint=mid, session="ETH" if N.is_eth(cs[pat["a"]["index"]][0]) else "RTH")

    return failure_swings(candles, tick=tick, max_confirm=max_confirm, step=step, _filter=filt)
