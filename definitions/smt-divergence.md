English | [中文](zh-CN/smt-divergence.md) | [日本語](ja/smt-divergence.md) | [Русский](ru/smt-divergence.md)

# SMT Divergence (Smart Money Technique)

Concept popularized by ICT: when correlated markets that normally move together stop doing so, the divergence ("crack in correlation") is read as information about relative strength or weakness. ICT gives no numeric rule for which swings to compare, so this library uses fixed time cycles. The cycle choices below are parameter choices.

![Cycle SMT schematic](../images/smt-cycle.png)

## 1. What it is

Two markets that normally move together are compared over the same time window. When one trades beyond its prior swing high (or low) and the other does not, the correlation has diverged.

Pairs can be positively correlated (for example equity index futures, or two correlated currency pairs) or inversely correlated (for example a currency against the dollar index, with the comparison mirrored).

## 2. Time-cycle rules

1. Detection runs on the chart's own timeframe; both markets are compared on the same bars. Only timestamps present in both markets are used.
2. The day is cut into fixed cycles of one length. Supported lengths: minute lengths that divide 1440 (for example 10, 15, 30, 60, 120, 180, 240) and `"1d"`.
   - Minute lengths align to 00:00 New York time, except 90 (from 01:00) and 240 (from 18:00).
   - `"1d"` is the 18:00 to 17:00 New York session; its previous cycle is the most recent earlier session that has bars.
   - For intraday lengths the previous cycle is the one immediately before; if it has no bars, the cycle is skipped.
3. **Swing 1:** the previous cycle's high (bearish) or low (bullish), per market.
4. **SMT:** scanning the current cycle's bars in order, one market trades strictly beyond its swing 1 while the other has not. The SMT bar is the first such bar and may be the cycle's first bar. If both markets take their levels on the same bar, there is no SMT for that direction in that cycle.
5. **Ties:** an exactly equal high or low counts as not swept.
6. **Swing 2** (for drawing): the sweeping market's SMT-bar extreme; the other market's extreme from the cycle start up to the SMT bar.
7. Only the first bearish and the first bullish SMT in a cycle are reported. If one bar fires both, both are kept.

## 3. State at a check candle

`smt_state_at()` reports the SMT state as of the close of a chosen candle, for the cycle containing it:

- `valid`: exactly one market has traded strictly beyond its own previous-cycle level;
- `both`: both have (no SMT, including when an earlier SMT was later invalidated by the other market);
- `neither`: neither has;
- `no_prior`: the previous cycle has no bars.

The low side is a bullish SMT; the high side is a bearish SMT. Nothing after the check candle counts.

## Not included

Invalidation tracking over time, a third market, entries, stops and targets.

## Code

`ict_blocks/smt_cycle.py`: `smt_cycles(a, b, length, names=("A", "B"), tick=None)`, `smt_state_at(a, b, check_time, length, ...)`.
