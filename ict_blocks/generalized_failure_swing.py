"""Generalized failure swing, per the definition page.

Definition (see definitions/generalized-failure-swing.md). Read forward from A.
Bearish case (M); bullish (W) is the mirror.
  A (step 1):   a confirmed swing HIGH (bullish: swing LOW) per swing_points.py. It is the start,
                and it is the swing the later retest fails to take. Every such swing is walked
                forward on its own.
  Step 2:       a confirmed swing LOW (bullish: swing HIGH) after A. No candle after A and before
                that swing trades strictly beyond A (bearish: strictly above A's high; bullish:
                strictly below A's low). A candle level with A is allowed.
  B (step 3):   a confirmed swing HIGH (bullish: swing LOW) after a step-2 swing. B stays on the
                failure side of A (bearish: B's high at or below A's high; bullish: B's low at or
                above A's low). Equal highs (bearish) and equal lows (bullish) count. No candle
                after A and before B trades strictly beyond A. Each such B is its own failure
                swing. One A can start several.
  L:            if several step-2 swings sit between A and B, L is the lowest (bullish: the
                highest). A tie goes to the earlier one.
  Displacement: a fair value gap in the failure swing's direction, or a merged chain of
                imbalances, whose zone contains L, edge included. The chain rule is the one in
                generalized_breaker_chain_confirm.py (mode A): library FVGs, zone already
                including any volume-imbalance extension, and library VIs; same direction;
                touching or adjacent; no opposite-direction gap in the window; no opposite-colour
                candle between members (a doji is not opposite). The post-B suffix is the members
                whose first candle is at or after B, and it must contain at least one FVG. Candle
                1 of the displacement may be B's candle, not an earlier one. The confirmation
                candle is candle 3 of a single FVG, or the last candle of the chain. The earliest
                such candle confirms.
  60 candles:   the confirmation candle is at most `max_confirm` candles after A (default 60).
                Index of the confirmation candle <= A's index + max_confirm. This is not the
                both-ends count used by the generalized breaker. The trader's choice, not ICT.
  Zone:         from L up to B's high (bullish: B's low up to L).
Not part of the definition: the mitigation block candle, entries, stops, the draw on liquidity, orders.

A candle strictly between A and B that trades strictly beyond A invalidates that pair only. A is
not used to start the failure swing, and the next swing in A's direction that forms as time
passes is its own start.

Other choices, carried from the previous page and not changed by the forward reading:
  - Only what is known at the confirmation candle is used. B must already be confirmed
    (confirmed_index <= the confirmation candle). The FVG fill scan (which looks ahead) is not used.
  - A run of equal highs or lows that swing_points collapses is placed at its first candle.
  - `unconfirmed` lists A/L/B patterns with no qualifying displacement in time. An A with no valid
    B is not returned.

Candles are (time, open, high, low, close), `time` = open time in unix seconds UTC. Pass `tick`
(e.g. 0.25). `step` as in fair_value_gap.py (inferred if omitted; >= 86400 means no time-gap check).
"""
from __future__ import annotations
from .swing_points import swing_highs, swing_lows
from .fair_value_gap import fair_value_gaps, _k
from .generalized_breaker_chain_confirm import imbalance_items, chains_upto, _pick_suffix

DEFAULT_MAX_CONFIRM = 60  # the trader's choice, not an ICT number


def _prep(candles, tick, step):
    cs = [tuple(c[:5]) for c in candles]
    n = len(cs)
    sw_in = [(c[0], c[2], c[3]) for c in cs]
    sh, sl = swing_highs(sw_in, tick), swing_lows(sw_in, tick)
    if step is None and n > 1:
        diffs = [cs[i + 1][0] - cs[i][0] for i in range(n - 1)]
        step = max(set(diffs), key=diffs.count)
    ohlc = [(c[0], c[1], c[2], c[3], c[4]) for c in cs]
    gaps = sorted(fair_value_gaps(ohlc, tick=tick, step=step), key=lambda g: g["index"])
    items = imbalance_items(ohlc, tick=tick, step=step)
    return cs, sh, sl, gaps, items


def _beyond_a(kind, candle, level, k):
    """Strict trade beyond A. Bearish: high > A. Bullish: low < A. Level with A is not beyond."""
    return (k(candle[2]) > level) if kind == "bear" else (k(candle[3]) < level)


def _first_beyond(cs, kind, start, level, k):
    """First index >= start that trades strictly beyond A, or None."""
    for j in range(start, len(cs)):
        if _beyond_a(kind, cs[j], level, k):
            return j
    return None


def _on_failure_side(kind, b_price, level, k):
    """Bearish: B's high at or below A. Bullish: B's low at or above A. Equals count."""
    return k(b_price) <= level if kind == "bear" else k(b_price) >= level


def patterns(candles, tick=None):
    """All A/L/B failure-swing patterns (no displacement check). Yields dict(kind, a, l, b).

    kind 'bear' means A and B are swing highs and L a swing low; 'bull' is the mirror.
    Each later B that stays on the failure side of A, with no candle strictly between them
    trading strictly beyond A, is its own pattern.
    """
    cs = [tuple(c[:5]) for c in candles]
    sw_in = [(c[0], c[2], c[3]) for c in cs]
    sh, sl = swing_highs(sw_in, tick), swing_lows(sw_in, tick)
    return _patterns(sh, sl, cs, tick)


def _patterns(sh, sl, cs, tick):
    k = lambda x: _k(x, tick)
    out = []
    for kind, ext, mid in (("bear", sh, sl), ("bull", sl, sh)):
        for a in ext:
            ai = a["index"]
            lvl = k(a["price"])
            # First candle after A that trades strictly beyond A. A B at or after it has that
            # candle between them (or is that candle) and cannot pair with this A.
            breach = _first_beyond(cs, kind, ai + 1, lvl, k)
            for b in ext:
                bi = b["index"]
                if bi <= ai:
                    continue
                if breach is not None and breach < bi:
                    continue
                if not _on_failure_side(kind, b["price"], lvl, k):
                    continue
                between = [m for m in mid if ai < m["index"] < bi]
                if not between:
                    continue
                # Lowest step-2 swing (bullish: highest). A tie goes to the earlier index.
                if kind == "bear":
                    l = min(between, key=lambda m: (k(m["price"]), m["index"]))
                else:
                    l = min(between, key=lambda m: (-k(m["price"]), m["index"]))
                out.append(dict(kind=kind, a=a, l=l, b=b))
    return out


def _fvg_record(zone, gaps, level, k):
    """The FVG that ends this suffix and whose own zone contains L, if there is one.

    A merged chain that covers L only by joining members leaves this None. The record's
    `chain` is the displacement in that case.
    """
    if not zone:
        return None
    for x in zone["items"]:
        if x["type"] != "FVG" or x["b"] != zone["b"]:
            continue
        if k(x["bottom"]) <= level <= k(x["top"]):
            idx = x["a"] + 1
            for g in gaps:
                if g["kind"] == x["kind"] and g["index"] == idx:
                    return g
    return None


def _confirm_all(pats, cs, gaps, items, tick, max_confirm):
    """Earliest post-B chain suffix whose zone contains L. A one-member FVG is that suffix."""
    k = lambda x: _k(x, tick)
    found = {}
    if not pats or not items:
        return found
    remaining = {id(p): p for p in pats}
    for t in sorted({x["b"] for x in items}):
        if not remaining:
            break
        chains = chains_upto(cs, items, t)
        done = []
        for key, p in remaining.items():
            ai, bi = p["a"]["index"], p["b"]["index"]
            # At most max_confirm candles after A. Not the breaker's both-ends count.
            max_b = ai + max_confirm
            if t > max_b:
                continue
            lvl = k(p["l"]["price"])
            cf, zone = _pick_suffix(
                chains, p["kind"], bi, lvl, tick, True, True, max_b,
                min_b=p["b"]["confirmed_index"],
            )
            if cf is not None and cf <= t:
                found[key] = (cf, zone, _fvg_record(zone, gaps, lvl, k))
                done.append(key)
        for key in done:
            remaining.pop(key, None)
    return found


def _record(p, conf, gap, chain):
    kind = p["kind"]
    lp, bp = p["l"]["price"], p["b"]["price"]
    bottom, top = (lp, bp) if kind == "bear" else (bp, lp)
    return dict(kind=kind, a=p["a"]["index"], l=p["l"]["index"], b=p["b"]["index"], a_price=p["a"]["price"],
                l_price=lp, b_price=bp, bottom=bottom, top=top, swing_a=p["a"], swing_l=p["l"],
                swing_b=p["b"], confirm=conf, gap=gap, chain=chain)


def failure_swings(candles, tick=None, max_confirm=DEFAULT_MAX_CONFIRM, step=None, _filter=None):
    """Returns (confirmed, unconfirmed). Record: dict(kind, a, l, b, a_price, l_price, b_price, bottom, top,
    swing_a, swing_l, swing_b, confirm, gap, chain). kind 'bear' = bearish failure swing (M), 'bull' = mirror (W).

    Indices refer to `candles`. `gap` is the confirming fair value gap when that gap's own zone contains L
    and its candle 3 is the confirmation candle; otherwise None. `chain` is the confirming suffix (a single
    FVG is a one-member chain), or None when the pattern is unconfirmed. `_filter(pattern, candles)` (used
    by failure_swing_htf.py) may return None to drop a pattern or a dict of extra fields to add.
    """
    cs, sh, sl, gaps, items = _prep(candles, tick, step)
    kept = []
    extras = []
    for p in _patterns(sh, sl, cs, tick):
        extra = {}
        if _filter is not None:
            extra = _filter(p, cs)
            if extra is None:
                continue
        kept.append(p)
        extras.append(extra)
    found = _confirm_all(kept, cs, gaps, items, tick, max_confirm)
    done, open_ = [], []
    for p, extra in zip(kept, extras):
        cf, zone, gap = found.get(id(p), (None, None, None))
        rec = _record(p, cf, gap, zone)
        rec.update(extra)
        (done if cf is not None else open_).append(rec)
    key = lambda r: (r["a"], r["b"], r["kind"])
    return sorted(done, key=key), sorted(open_, key=key)
