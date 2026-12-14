"""Time-cycle SMT divergence, per definitions/smt-divergence.md.

Two correlated markets (e.g. NQ vs ES) on the same 1m bars. The day is cut into fixed time cycles of one length
(the trader's choice). For each cycle:
  Swing 1:   the PREVIOUS cycle's high (bearish) and low (bullish), per market.
  SMT:       scanning the cycle's bars in order, one market trades STRICTLY beyond its swing 1 while the other has
             not. An exactly equal high/low counts as unswept. If both take their levels on the same bar, there is
             no SMT for that direction in that cycle. The SMT bar may be the cycle's first bar.
  One per direction per cycle: only the first bearish and the first bullish SMT count; if one bar fires both,
             both are kept.
  Swing 2 (drawing only): the sweeping market's SMT-bar high/low; the other market's highest high (bear) or
             lowest low (bull) from the cycle start up to and including the SMT bar.
Not part of the definition: FVG confirmation, an "other market swept later" flag, which market to trade.

Cycle alignment (New York wall clock, DST-aware):
  - minute lengths that divide 1440 align to 00:00 ET (10, 15, 30, 60 ...), except
  - 90 aligns to 01:00 ET (... 07:00, 08:30, 10:00 ...) and 240 to 18:00 ET (18, 22, 02, 06, 10, 14);
  - "1d": the 18:00-17:00 ET futures session; its swing 1 is the most recent earlier session that has bars
    (so Monday uses Friday's session).
  For intraday lengths the previous cycle is the immediately preceding cycle in time; if it has no bars
  (e.g. the 17:00 hour), the cycle is skipped.
Candles are (time, open, high, low, close), time = candle open in unix seconds UTC. Only timestamps present in
both markets are used. Pass `tick` (e.g. 0.25) to compare prices on the tick grid.
"""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
SUGGESTED_CYCLES = (10, 15, 30, 60, 90, 240)   # a suggestion only; the trader picks
ANCHOR = {90: 60, 240: 18 * 60, "1d": 18 * 60}  # minutes after local midnight; default 0


def _k(x, tick):
    return round(x / tick) if tick else x


def _cycle(t, length):
    """(ordinal, start_ts, end_ts) of the cycle containing unix time t."""
    lt = datetime.fromtimestamp(t, timezone.utc).astimezone(ET)
    L = 1440 if length == "1d" else int(length)
    if 1440 % L:
        raise ValueError("cycle length must divide 1440 minutes, or be '1d'")
    a = ANCHOR.get(length, 0)
    m = lt.hour * 60 + lt.minute - a
    d = lt.date()
    if m < 0:
        d -= timedelta(days=1); m += 1440
    k = m // L
    day0 = datetime(d.year, d.month, d.day, tzinfo=ET)
    start = day0 + timedelta(minutes=a + k * L)
    end = day0 + timedelta(minutes=a + (k + 1) * L - (60 if length == "1d" else 0))
    # wall-clock arithmetic via naive add then re-localise, so DST days keep ET boundaries
    s = datetime(start.year, start.month, start.day, start.hour, start.minute, tzinfo=ET).timestamp()
    e = datetime(end.year, end.month, end.day, end.hour, end.minute, tzinfo=ET).timestamp()
    return d.toordinal() * (1440 // L) + k, s, e


def smt_cycles(a, b, length, names=("A", "B"), tick=None):
    """Returns a list of SMT dicts sorted by bar time:
    kind ('bear'|'bull'), swept (market name), bar (index into the common timeline), time, cycle_start, cycle_end,
    swing1 {name: (time, price)}, swing2 {name: (time, price)}."""
    A = {c[0]: tuple(c[1:5]) for c in a}
    B = {c[0]: tuple(c[1:5]) for c in b}
    ts = sorted(set(A) & set(B))
    D = {names[0]: A, names[1]: B}
    cyc = {}
    for i, t in enumerate(ts):
        o, s, e = _cycle(t, length)
        cyc.setdefault(o, [s, e, []])[2].append(i)
    order = sorted(cyc)
    out = []
    for pos, o in enumerate(order):
        if length == "1d":
            prev = order[pos - 1] if pos else None
        else:
            prev = o - 1 if (o - 1) in cyc else None
        if prev is None:
            continue
        pidx, (cs, ce, idx) = cyc[prev][2], cyc[o]
        for kind in ("bear", "bull"):
            f = 1 if kind == "bear" else 2            # high or low within (o, h, l, c)
            best = max if kind == "bear" else min
            s1 = {}
            for m in names:
                i1 = best(pidx, key=lambda i: D[m][ts[i]][f])
                s1[m] = (ts[i1], D[m][ts[i1]][f])
            beyond = (lambda p, lv: _k(p, tick) > _k(lv, tick)) if kind == "bear" else \
                     (lambda p, lv: _k(p, tick) < _k(lv, tick))
            for i in idx:
                sw = [m for m in names if beyond(D[m][ts[i]][f], s1[m][1])]
                if len(sw) == 2:
                    break                              # both on the same bar: no SMT this direction/cycle
                if len(sw) == 1:
                    m = sw[0]; other = names[1] if m == names[0] else names[0]
                    upto = [j for j in idx if j <= i]
                    j2 = best(upto, key=lambda j: D[other][ts[j]][f])
                    out.append(dict(kind=kind, swept=m, bar=i, time=ts[i], cycle_start=cs, cycle_end=ce,
                                    swing1=dict(s1), swing2={m: (ts[i], D[m][ts[i]][f]),
                                                             other: (ts[j2], D[other][ts[j2]][f])}))
                    break                              # first per direction per cycle
    return sorted(out, key=lambda r: (r["time"], r["kind"]))


def smt_state_at(a, b, check_time, length, names=("A", "B"), tick=None):
    """SMT state as of a check candle (definitions/smt-divergence.md section 14).

    check_time: open time (unix seconds UTC) of the check candle. The check moment is that candle's close; no bar after it counts.
    Cycle = the time cycle containing the check candle. Each market's level = its own previous-cycle high/low
    (same previous-cycle rule as smt_cycles). Bars = timestamps present in both markets, from the current cycle's
    start through the check candle inclusive. Per side:
      'valid'    exactly one market traded strictly beyond its own level, the other has not (equal = not a break)
      'both'     both markets traded beyond -> no SMT (even if an SMT fired earlier and was later invalidated)
      'neither'  neither traded beyond -> no SMT
      'no_prior' the previous cycle has no bars -> no verdict
    The low side is a bullish SMT, the high side a bearish SMT.
    Returns {'cycle_start', 'cycle_end', 'low': {...}, 'high': {...}}; each side dict has
      kind ('bull'|'bear'), state, swept (market name or None), held (market name or None),
      level {name: price} (None if no_prior), first_break {name: unix time or None}.
    Exactly two markets (one pair); with a third market, call it once per pair (chart vs B, chart vs C)."""
    A = {c[0]: tuple(c[1:5]) for c in a}
    B = {c[0]: tuple(c[1:5]) for c in b}
    D = {names[0]: A, names[1]: B}
    o, cs, ce = _cycle(check_time, length)
    ts = sorted(t for t in set(A) & set(B) if t <= check_time)
    by = {}
    for t in ts:
        by.setdefault(_cycle(t, length)[0], []).append(t)
    if length == "1d":
        earlier = [k for k in by if k < o]
        prev = max(earlier) if earlier else None
    else:
        prev = o - 1 if (o - 1) in by else None
    cur = by.get(o, [])
    out = {"cycle_start": cs, "cycle_end": ce}
    for side, kind, f, best in (("low", "bull", 2, min), ("high", "bear", 1, max)):
        if prev is None:
            out[side] = dict(kind=kind, state="no_prior", swept=None, held=None, level=None,
                             first_break={m: None for m in names})
            continue
        lvl = {m: best(D[m][t][f] for t in by[prev]) for m in names}
        beyond = (lambda p, lv: _k(p, tick) < _k(lv, tick)) if kind == "bull" else \
                 (lambda p, lv: _k(p, tick) > _k(lv, tick))
        fb = {m: next((t for t in cur if beyond(D[m][t][f], lvl[m])), None) for m in names}
        took = [m for m in names if fb[m] is not None]
        if len(took) == 2:
            st, sw, hd = "both", None, None
        elif len(took) == 1:
            st, sw = "valid", took[0]; hd = names[1] if sw == names[0] else names[0]
        else:
            st, sw, hd = "neither", None, None
        out[side] = dict(kind=kind, state=st, swept=sw, held=hd, level=lvl, first_break=fb)
    return out
