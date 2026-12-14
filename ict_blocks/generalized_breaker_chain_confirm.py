"""Merged-chain confirm for the generalized breaker.

A variant of the single-FVG confirm in generalized_breaker.py. The definition page
(definitions/generalized-breaker.md) uses the single 3-candle fair value gap (including
its volume-imbalance extension). This module confirms with a merged chain of imbalances
instead.

Chain join rule (VIs included):
  items = every library FVG (zone already includes its VI extension) and every library VI,
  sorted by first candle then last. A gap joins the current chain only if all hold:
    1. same direction;
    2. touching or adjacent candles (this first candle <= chain last candle + 1);
    3. no opposite-direction gap whose first candle lies in [chain first, this first];
    4. no opposite-colour candle after the chain's last candle and at or before this
       gap's first candle (bull chain: close < open; a doji is not opposite).
  Zone = lowest bottom to highest top of the members (holes sit inside the zone).
  An FVG member's last candle is its candle 3; a VI member's last candle is its candle 2.

Both added conditions of the definition page apply to this variant (the trader's choices, not ICT rules):
  Raid first:     candidates come from generalized_breakers, which walks forward from each step-1 swing.
                  A step-1 swing already traded strictly beyond before the step-2 candle is not paired with
                  that step-2 candle (generalized_breaker.py, choice G). The step-2 candle itself may be the
                  raid. The max_confirm window inside generalized_breakers does not drop a legged pair, so a
                  pair whose single FVG falls outside the window is still offered to the chain.
  Extreme intact: no candle after the breaker candle and before candle 1 of the confirming chain zone trades
                  strictly above the breaker candle's high (bearish: strictly below its low). Candle 1 of the
                  chain zone is the first candle of the first member (FVG or VI) of the post-leg suffix. It is
                  not tested, and neither are the later candles. A suffix that fails does not qualify, so a
                  later suffix of another chain may still confirm; if none qualifies the candidate stays in
                  `unconfirmed` (it has a leg but no qualifying chain). Equal to the extreme is allowed.
                  Because the tested range only grows with candle 1, a later suffix that starts at or after a
                  failing suffix's candle 1 can never pass where that one failed.

Mode A (the default):
  After the leg, build causal bull/bear chains (VIs included). Use the post-leg suffix
  of a chain (members whose first candle is at or after the leg) so a confirming FVG
  that joins a pre-leg chain is not lost. Require at least one FVG in the suffix.
  Confirm at the first moment the suffix zone contains the breaker high (bull) or low
  (bear), edge included. Confirm candle = the suffix's last candle, still within
  max_confirm candles of the step-1 swing, both ends counted (default 60, the trader's
  choice, not an ICT number): confirm index <= step-1 index + max_confirm - 1.
"""
from __future__ import annotations

from .fair_value_gap import fair_value_gaps, _k
from .generalized_breaker import DEFAULT_MAX_CONFIRM, confirm_deadline, generalized_breakers
from .volume_imbalance import volume_imbalances


def _norm(candles):
    out = []
    for c in candles:
        if isinstance(c, dict):
            c = (c["time"], c["open"], c["high"], c["low"], c["close"])
        out.append((int(c[0]), float(c[1]), float(c[2]), float(c[3]), float(c[4])))
    return out


def _opposite_colour(c, kind):
    """Opposite-direction candle. A doji (close == open) is not opposite."""
    return c[4] < c[1] if kind == "bull" else c[4] > c[1]


def imbalance_items(candles, tick=None, step=None):
    """Every library FVG (with its VI extension) and every library VI, sorted by first candle then last.

    Each item is dict(type, kind, bottom, top, a, b) where `a` is the first candle index
    and `b` is the last (FVG candle 3, VI candle 2).
    """
    cs = _norm(candles)
    if step is None and len(cs) > 1:
        diffs = [cs[i + 1][0] - cs[i][0] for i in range(len(cs) - 1)]
        step = max(set(diffs), key=diffs.count)
    items = []
    for g in fair_value_gaps(cs, tick=tick, step=step):
        items.append(dict(type="FVG", kind=g["kind"], bottom=g["bottom"], top=g["top"],
                          a=g["index"] - 1, b=g["index"] + 1))
    for v in volume_imbalances(cs, tick=tick, step=step):
        items.append(dict(type="VI", kind=v["kind"], bottom=v["bottom"], top=v["top"],
                          a=v["index"] - 1, b=v["index"]))
    items.sort(key=lambda x: (x["a"], x["b"]))
    return items


def chain_imbalances(candles, items):
    """Merge `items` into chains with the join rule above. Not causal by itself: pass only items that have closed."""
    cs = _norm(candles)
    chains = []
    for x in items:
        c = chains[-1] if chains else None
        joins = (
            c is not None and c["kind"] == x["kind"]
            and x["a"] <= c["b"] + 1
            and not any(y["kind"] != x["kind"] and c["a"] <= y["a"] <= x["a"] for y in items)
            and not any(_opposite_colour(cs[k], x["kind"]) for k in range(c["b"] + 1, x["a"] + 1))
        )
        if joins:
            c["items"].append(x)
            c["b"] = max(c["b"], x["b"])
            c["bottom"] = min(c["bottom"], x["bottom"])
            c["top"] = max(c["top"], x["top"])
        else:
            chains.append(dict(kind=x["kind"], a=x["a"], b=x["b"],
                               bottom=x["bottom"], top=x["top"], items=[x]))
    return chains


def chains_upto(candles, items, t):
    """Causal snapshot: chains formed from items whose last candle is <= t."""
    return chain_imbalances(candles, [x for x in items if x["b"] <= t])


def _suffix(chain, leg):
    members = [x for x in chain["items"] if x["a"] >= leg]
    if not members:
        return None
    return dict(
        kind=chain["kind"],
        a=members[0]["a"],
        b=max(x["b"] for x in members),
        bottom=min(x["bottom"] for x in members),
        top=max(x["top"] for x in members),
        items=members,
        n=len(members),
        n_fvg=sum(x["type"] == "FVG" for x in members),
        n_vi=sum(x["type"] == "VI" for x in members),
        has_fvg=any(x["type"] == "FVG" for x in members),
    )


def _extreme_intact(cs, kind, bi, tick):
    """True for a candle-1 index `a` when no candle in bi + 1 .. a - 1 trades strictly beyond the breaker candle's
    high (bullish) or low (bearish). Candle `a` itself is not tested."""
    k = lambda p: _k(p, tick)
    if kind == "bull":
        ext = k(cs[bi][2])
        return lambda a: not any(k(cs[j][2]) > ext for j in range(bi + 1, a))
    ext = k(cs[bi][3])
    return lambda a: not any(k(cs[j][3]) < ext for j in range(bi + 1, a))


def _pick_suffix(chains, kind, leg, level, tick, require_fvg, suffix_from_leg, max_b, intact=None, min_b=None):
    """`intact(a)`, if given, must be true for the zone's candle 1 `a` (the extreme-intact test).

    `min_b`, if given, drops a suffix whose last candle is strictly before that index.
    The failure swing uses it so B is already confirmed. The breaker does not.
    """
    k = lambda p: _k(p, tick)
    best, best_z = None, None
    for c in chains:
        if c["kind"] != kind:
            continue
        if suffix_from_leg:
            z = _suffix(c, leg)
        else:
            if c["a"] < leg:
                continue
            z = dict(kind=c["kind"], a=c["a"], b=c["b"], bottom=c["bottom"], top=c["top"],
                     items=list(c["items"]), n=len(c["items"]),
                     n_fvg=sum(x["type"] == "FVG" for x in c["items"]),
                     n_vi=sum(x["type"] == "VI" for x in c["items"]),
                     has_fvg=any(x["type"] == "FVG" for x in c["items"]))
        if z is None:
            continue
        if require_fvg and not z["has_fvg"]:
            continue
        if z["b"] > max_b:
            continue
        if min_b is not None and z["b"] < min_b:
            continue
        if intact is not None and not intact(z["a"]):
            continue
        if k(z["bottom"]) <= level <= k(z["top"]):
            if best is None or z["b"] < best:
                best, best_z = z["b"], z
    return best, best_z


def generalized_breakers_chain_confirm(
    candles,
    tick=None,
    max_confirm=DEFAULT_MAX_CONFIRM,
    step=None,
    require_fvg=True,
    suffix_from_leg=True,
):
    """Generalized breakers confirmed with a merged imbalance chain (mode A by default).

    Returns (blocks, unconfirmed) in the same shape as generalized_breakers, plus
    `chain` on each record (the confirming suffix zone, or None). `gap` is still
    the single-FVG confirm from generalized_breakers, or None if there was none;
    `confirm` is the chain confirm candle (suffix last candle).

    Raid first and extreme intact (see the module docstring) apply here too.
    The 60-candle count is taken forward from the step-1 swing (`prior_swing`), both ends
    counted, via `confirm_deadline`: the suffix's last candle must be
    <= step-1 index + max_confirm - 1. Every legged pair from `generalized_breakers`
    is a candidate, including pairs that single-FVG window left unconfirmed, so the
    chain is not dropped by a breaker-candle window before it is checked.

    `require_fvg=True` and `suffix_from_leg=True` are mode A. Set `suffix_from_leg=False`
    to require the whole chain to start at or after the leg (sensitivity B).
    Set `require_fvg=False` to allow VI-only chains (sensitivity C).
    """
    cs = _norm(candles)
    blocks, unconfirmed = generalized_breakers(cs, tick=tick, max_confirm=max_confirm, step=step)
    cands = list(blocks) + list(unconfirmed)
    if not cands:
        return [], []
    items = imbalance_items(cs, tick=tick, step=step)
    times = sorted({x["b"] for x in items})
    found = {}
    remaining = {id(r): r for r in cands}
    for t in times:
        if not remaining:
            break
        chains = chains_upto(cs, items, t)
        done = []
        for key, r in remaining.items():
            bi, leg = r["candle"], r["leg"]
            # Both ends counted from the step-1 swing, not from the breaker candle.
            deadline = confirm_deadline(r["prior_swing"]["index"], max_confirm)
            if t > deadline:
                continue
            level = _k(r["top"] if r["kind"] == "bull" else r["bottom"], tick)
            cf, z = _pick_suffix(chains, r["kind"], leg, level, tick,
                                 require_fvg, suffix_from_leg, deadline,
                                 intact=_extreme_intact(cs, r["kind"], bi, tick))
            if cf is not None and cf <= t:
                found[key] = (cf, z)
                done.append(key)
        for key in done:
            remaining.pop(key, None)
    out_blocks, out_unconf = [], []
    for r in cands:
        rec = dict(r)
        pair = found.get(id(r))
        if pair:
            rec["confirm"], rec["chain"] = pair
            # Size from the step-1 swing through this chain's confirmation candle, both ends counted.
            rec["candle_count"] = pair[0] - rec["prior_swing"]["index"] + 1
        else:
            rec["confirm"] = None
            rec["chain"] = None
            rec["candle_count"] = None
        (out_blocks if rec["confirm"] is not None else out_unconf).append(rec)
    key = lambda r: (r["candle"], r["kind"])
    return sorted(out_blocks, key=key), sorted(out_unconf, key=key)
