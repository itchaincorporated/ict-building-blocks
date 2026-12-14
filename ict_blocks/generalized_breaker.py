"""Generalized breaker, per the definition page.

Definition (see definitions/generalized-breaker.md). Bullish case; bearish is the mirror.
A variant of breaker.py with NO sweep of a monthly/weekly/daily level. Read forward from the step-1 swing.
  Step-1 swing:    a confirmed swing LOW (bearish: swing HIGH) per swing_points.py. It is identified first,
                   and it is the swing that gets raided. Every such swing is walked forward on its own.
  Step-2 swing:    a confirmed swing HIGH (bearish: swing LOW) after that step-1 swing. Each one with no
                   candle strictly between them trading strictly beyond the step-1 swing is its own breaker
                   candle. One step-1 swing can start several breakers. The step-2 candle itself may be the
                   candle that raids the step-1 swing.
  Breaker candle:  the step-2 swing candle (first candle of a collapsed equal run), any colour.
  Raid first:      no candle after the step-1 swing and before the step-2 swing trades strictly beyond the
                   step-1 swing (bullish: strictly below; bearish: strictly above). A candle level with it is
                   allowed. The raid is the first candle at or after the step-2 swing that does trade strictly
                   beyond it, so the step-2 candle may be the raid and a later candle may be the raid. A candle
                   strictly between them invalidates that pair only. The trader's choice, not an ICT rule.
  Zone:            the breaker candle's whole range (low to high). Mean threshold = midpoint.
  Leg:             the raid. The first candle at or after the step-2 swing candle whose low is strictly below
                   the step-1 swing low (bearish: high strictly above the step-1 swing high), on the tick grid.
                   A touch does not count.
  Extreme intact:  no candle after the breaker candle and before candle 1 of the confirming gap trades strictly
                   above the breaker candle's high (bearish: strictly below its low). The gap's own candles are
                   what break it. The trader's choice, not an ICT rule.
  Confirmation:    a fair value gap in the breaker's direction (fair_value_gap.py, incl. its time-gap rule) whose
                   zone contains the breaker candle's high (bullish) or low (bearish), edge included; the zone
                   includes any volume-imbalance extension (trader's choice). Candle 3 must fall within
                   `max_confirm` candles of the step-1 swing candle, both ends counted (default 60, the trader's
                   choice): the step-1 candle is candle 1, so candle 3's index must be
                   <= step-1 index + max_confirm - 1. The earliest qualifying gap (by candle 3) confirms;
                   its candle 3 is the confirming candle.
Not part of the definition: retest, freshness, invalidation, the expected draw on liquidity, stops, entries, orders.
The 60 (max_confirm) is a discretionary choice by the trader, not an ICT number.
A variant that confirms with a merged chain of imbalances instead of a single FVG
lives in generalized_breaker_chain_confirm.py.

Implementation choices:
  A. Walk forward from each step-1 swing. Do not look backward from a breaker candle for the most recent
     opposite swing. A pair is (one step-1 swing, one later step-2 swing). Every valid pair is its own record,
     so one breaker candle can be reported for more than one still-intact step-1 swing, and one step-1 swing
     can be reported with several breaker candles.
  B. The leg is the first candle at index >= the step-2 candle (and >= the step-1 swing's confirmed_index)
     that trades strictly beyond the step-1 swing. The step-2 candle may be that candle.
  C. Both ends counted from the step-1 swing: confirm index <= step-1 index + max_confirm - 1.
     `confirm_deadline` is that last allowed index. The reported `candle_count` is
     confirm index - step-1 index + 1, or None when the pair is unconfirmed.
  D. "The gap comes after the leg": gap candle 1 may BE the leg candle, not an earlier one.
  E. Only information available at the confirming candle is used. The step-2 swing must already be confirmed
     (confirmed_index <= candle 3). The gap is complete at its candle 3. The FVG's own fill-event scan
     (looks ahead) is not used here.
  F. `unconfirmed` lists pairs that HAVE a leg but no qualifying gap in time. A step-1 swing with no leg, and
     a pair whose step-1 swing was already traded strictly beyond before the step-2 candle, are not returned
     at all. The max_confirm window does not drop a legged pair: it only decides whether a gap confirms it.
     The chain detector therefore still sees every legged pair.
  G. Raid first (the trader's choice). If any candle strictly after the step-1 index and strictly before the
     step-2 index trades strictly beyond the step-1 swing, that pair is not a breaker. Equal to the step-1
     swing is not beyond it.
  H. Extreme intact (the trader's choice). A gap qualifies only if no candle from breaker index + 1 up to
     candle 1 of the gap minus 1 trades strictly above the breaker candle's high (bearish: strictly below its
     low). Candle 1 of the gap is not tested (it may be the leg candle, choice D), nor are candles 2 and 3.
     A pair whose extreme is broken before every gap has no qualifying gap, so it is listed in `unconfirmed`
     if it has a leg. Equal to the extreme is not beyond it.

Time gaps: pass `step` (seconds per candle); if omitted it is inferred as the most common spacing between
consecutive candles; step >= 86400 means no time-gap check (fair_value_gap.py).
Candles are (time, open, high, low, close) with `time` the candle's open time in unix seconds UTC. Pass `tick`
(e.g. 0.25) to compare prices on the tick grid.
"""
from __future__ import annotations
from .swing_points import swing_highs, swing_lows
from .fair_value_gap import fair_value_gaps, _k

DEFAULT_MAX_CONFIRM = 60  # the trader's choice, not an ICT number


def confirm_deadline(step1_index, max_confirm):
    """Last candle index at which confirmation is allowed.

    Both ends are counted. The step-1 swing candle is candle 1, so a confirmation at
    `confirm_index` has size (confirm_index - step1_index + 1). That size is allowed
    when it is <= max_confirm, i.e. confirm_index <= step1_index + max_confirm - 1.
    """
    return step1_index + max_confirm - 1


def _beyond_start(kind, candle, level, k):
    """Strict raid of the step-1 swing. Bullish: low < level. Bearish: high > level."""
    return (k(candle[3]) < level) if kind == "bull" else (k(candle[2]) > level)


def _beyond_extreme(kind, candle, extreme, k):
    """Strict break of the breaker extreme. Bullish: high > extreme. Bearish: low < extreme."""
    return (k(candle[2]) > extreme) if kind == "bull" else (k(candle[3]) < extreme)


def _first_beyond(cs, kind, start, level, k):
    """First index >= start that raids the step-1 swing, or None."""
    for j in range(start, len(cs)):
        if _beyond_start(kind, cs[j], level, k):
            return j
    return None


def generalized_breakers(candles, tick=None, max_confirm=DEFAULT_MAX_CONFIRM, step=None):
    """Returns (blocks, unconfirmed). Each record: dict(kind, candle, swing, prior_swing, step1_swing, leg,
    bottom, top, mean_threshold, confirm, gap, candle_count). Indices refer to `candles`.

    `prior_swing` and `step1_swing` are the step-1 swing (the swing the leg raids), found by walking forward
    from that swing, not by looking backward from the breaker candle. `candle_count` is
    confirm index - step-1 index + 1, or None when `confirm` is None.
    """
    cs = [tuple(c[:5]) for c in candles]
    n = len(cs)
    k = lambda x: _k(x, tick)
    sw_in = [(c[0], c[2], c[3]) for c in cs]
    sh, sl = swing_highs(sw_in, tick), swing_lows(sw_in, tick)
    if step is None and n > 1:
        diffs = [cs[i + 1][0] - cs[i][0] for i in range(n - 1)]
        step = max(set(diffs), key=diffs.count)
    gaps = sorted(fair_value_gaps([(c[0], c[1], c[2], c[3], c[4]) for c in cs], tick=tick, step=step),
                  key=lambda g: g["index"])
    blocks, unconfirmed = [], []
    # Bullish starts at a swing low and breaks upward through a later swing high. Bearish is the mirror.
    for kind, step2_swings, step1_swings in (("bull", sh, sl), ("bear", sl, sh)):
        for start in step1_swings:
            si = start["index"]
            lvl = k(start["price"])
            # First candle after the step-1 swing that raids it. A step-2 at or before this index can still
            # pair with the start; a step-2 after it has the raid strictly between them.
            breach = _first_beyond(cs, kind, si + 1, lvl, k)
            for w in step2_swings:
                bi = w["index"]
                if bi <= si:
                    continue
                if breach is not None and breach < bi:                  # choice G: raid strictly between
                    continue
                leg_from = max(bi, start["confirmed_index"])
                if breach is None:
                    leg = None
                elif breach >= leg_from:
                    leg = breach                                      # choice B: first raid at or after step 2
                else:
                    leg = _first_beyond(cs, kind, leg_from, lvl, k)
                if leg is None:
                    continue                                          # choice F: no leg, no candidate
                hi, lo = cs[bi][2], cs[bi][3]
                extreme = k(hi) if kind == "bull" else k(lo)
                deadline = confirm_deadline(si, max_confirm)          # choice C
                conf = gap = None
                for g in gaps:
                    if g["kind"] != kind:
                        continue
                    c1, c3 = g["index"] - 1, g["index"] + 1
                    if c1 < leg or c3 > deadline or c3 >= n:          # choices C and D
                        continue
                    if w["confirmed_index"] > c3:                     # choice E: swing not yet known
                        continue
                    if not (k(g["bottom"]) <= extreme <= k(g["top"])):
                        continue
                    # choice H: extreme intact, between the breaker candle and candle 1 of the gap (c1 excluded)
                    if any(_beyond_extreme(kind, cs[j], extreme, k) for j in range(bi + 1, c1)):
                        continue
                    conf, gap = c3, g
                    break
                rec = dict(kind=kind, candle=bi, swing=w, prior_swing=start, step1_swing=start, leg=leg,
                           bottom=lo, top=hi, mean_threshold=(lo + hi) / 2, confirm=conf, gap=gap,
                           candle_count=(conf - si + 1) if conf is not None else None)
                (blocks if conf is not None else unconfirmed).append(rec)
    key = lambda r: (r["candle"], r["kind"], r["prior_swing"]["index"])
    return sorted(blocks, key=key), sorted(unconfirmed, key=key)
