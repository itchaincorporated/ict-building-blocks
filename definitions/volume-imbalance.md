English | [中文](zh-CN/volume-imbalance.md) | [日本語](ja/volume-imbalance.md) | [Русский](ru/volume-imbalance.md)

# Volume Imbalance (VI)

Concept popularized by ICT, who described this two-candle body gap as a "common gap" in earlier lessons. The exact rules below are choices of this library.

A volume imbalance is a gap between the **bodies** of two consecutive candles. The bullish case is written out; the bearish case is the mirror.

![Volume imbalance schematic](../images/volume-imbalance.png)

## Pattern

Two consecutive candles, candle 1 and candle 2. A candle's body runs from `min(open, close)` to `max(open, close)`.

- **Bullish VI:** the bottom of candle 2's body is strictly above the top of candle 1's body.
- **Bearish VI:** the top of candle 2's body is strictly below the bottom of candle 1's body.
- Wicks and candle colours do not matter.
- No minimum size: a one-tick gap counts. Bodies that only touch (edges equal) are not a gap. Comparisons use the tick grid when `tick` is passed.
- **Time gaps, intraday only:** when `step` (seconds per candle) is given and is below 86400, two candles that are not exactly `step` apart are separated by a session or weekend break, and the body gap between them is an opening gap, not a VI. On daily and higher timeframes (`step` of 86400 or more, or no `step`) there is no time-gap check.
- The VI is stamped with the time of candle 2 and exists once candle 2 has closed.

## Zone

The space between the two bodies: from the top of the lower body to the bottom of the higher body. No midpoint is marked.

## States and fill

A VI is **resting** until it is filled, with no time limit.

- **Filled:** a later candle, starting with the candle after candle 2, **closes strictly beyond the far edge**. For a bullish VI the far edge is the zone low; for a bearish VI it is the zone high.
- A wick through the zone, a close inside it, or a close exactly at the far edge is not a fill.

## Relation to the fair value gap

VIs are reported on their own. A VI in the same direction as a fair value gap, sitting between that gap's candles, can extend the gap's zone; see [fair-value-gap](fair-value-gap.md).

## Not included

Entries, stops, targets, inversion of a VI, opening gaps (new-day and new-week opening gaps), and size filters.

## Code

`ict_blocks/volume_imbalance.py`: `volume_imbalances(candles, tick=None, step=None)`.
