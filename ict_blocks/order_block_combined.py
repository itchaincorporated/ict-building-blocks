"""Combined order block (2016 location + 2022 confirmation), per the definition page.

Definition (see definitions/order-block-combined.md):
  1. Levels, sweep, ETH/RTH rules, candidate run, pick and body zone: exactly order_block_2016.
  2. Delivery flip (2022): first candle after the run closing above the run's first open (bull),
     or below it (bear).
  3. Confirming FVG (2022): candle 1 at/after the run's first candle with its wick range touching the
     zone; candle 3 after the run AND after the sweeping candle; candle 2 or candle 3 closing
     strictly beyond the zone, that closing candle also after the run and after the sweeping candle.
  4. Confirmation = later of the flip and gap candle 3, within `max_confirm` candles of the sweeping
     candle (candle 0). Default 20 is a DISCRETIONARY choice by the trader, not an ICT recommendation.
     The confirming candle must also trade strictly back beyond every swept level (bullish: high above the
     highest swept low; bearish: low below the lowest swept high); if it does not, a later qualifying gap may confirm.
  A sweep that does not confirm in time is not a block. No structure shift, freshness, stops or orders.

Returns (blocks, unconfirmed); indices refer to `candles`.
"""
from __future__ import annotations
from . import order_block_2016 as N
from .fair_value_gap import fair_value_gaps

DEFAULT_MAX_CONFIRM = 20   # discretionary (trader's choice), not an ICT number


def order_blocks_combined(candles, htf, tick=None, max_confirm=DEFAULT_MAX_CONFIRM,
                          single_candle=False, prior_bars=()):
    cs = [tuple(c[:5]) for c in candles]
    n = len(cs)
    k = lambda p: round(p / tick) if tick else p
    # candidates exactly as 2016: max_confirm=0 puts every sweep with a candidate in `unconfirmed`
    _, cands = N.order_blocks_2016(cs, htf, tick=tick, max_confirm=0,
                                   single_candle=single_candle, prior_bars=prior_bars)
    gaps = fair_value_gaps([(t, h, l, c) for t, o, h, l, c in cs], tick=tick)
    blocks, unconf = [], []
    for c in cands:
        kind = c["kind"]; s = c["sweep"]; a = c["run_start"]; b = c["run_end"]
        top = c["top"]; bot = c["bottom"]
        bull = kind == "bull"
        ref = cs[a][1]   # the run's first open
        flip = next((j for j in range(b + 1, n)
                     if (k(cs[j][4]) > k(ref) if bull else k(cs[j][4]) < k(ref))), None)
        lv = c["levels"]
        # the confirming candle (later of flip and gap candle 3) must also trade back strictly beyond every swept level
        bar = k(max(l["price"] for l in lv)) if bull else k(min(l["price"] for l in lv))
        back = (lambda j: k(cs[j][2]) > bar) if bull else (lambda j: k(cs[j][3]) < bar)
        best = None
        for g in gaps:
            if g["kind"] != kind:
                continue
            c1, c3 = g["index"] - 1, g["index"] + 1
            if c1 < a or c3 <= b or c3 <= s or c3 > s + max_confirm:
                continue
            if not (k(cs[c1][3]) <= k(top) and k(cs[c1][2]) >= k(bot)):
                continue
            beyond = (lambda j: k(cs[j][4]) > k(top)) if bull else (lambda j: k(cs[j][4]) < k(bot))
            if not any(j > b and j > s and beyond(j) for j in (c3 - 1, c3)):
                continue  # candle 2 or candle 3 must close beyond the zone
            if flip is None or not back(max(flip, c3)):
                continue
            if best is None or c3 < best[0]:
                best = (c3, g)
        if best is None or flip is None:
            unconf.append(c)
            continue
        c3, g = best
        conf = max(flip, c3)
        if conf > s + max_confirm:
            unconf.append(c)
            continue
        d = dict(c)
        d.update(flip=flip, gap=g, gap_c3=c3, confirm=conf, ref_open=ref)
        blocks.append(d)
    return blocks, unconf
