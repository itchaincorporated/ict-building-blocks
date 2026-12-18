English | [中文](zh-CN/generalized-failure-swing.md) | [日本語](ja/generalized-failure-swing.md) | [Русский](ru/generalized-failure-swing.md)

# Generalized Failure Swing

Concept popularized by ICT. A failure swing is a swing followed by a retest that fails to go beyond it (an M shape at highs, a W shape at lows), confirmed by a displacement break through the swing between them.

Swings are the confirmed swings of [swing-points](swing-points.md) on the chart timeframe. A candle level with a swing does not trade beyond it. Equal highs (bearish) or equal lows (bullish) count as the failure.

![Generalized failure swing schematic](../images/generalized-failure-swing.png)

## Bearish failure swing (M)

1. A swing high is identified: **A**.
2. One or more swing lows form after A, with no candle after A and before them trading strictly above A.
3. Later swing highs form after those swing lows. Each is a candidate **B**, the retest. B's high is at or below A's high, and no candle after A and before B trades strictly above A.
4. Later, price trades below a swing low between A and B with displacement (below). If several swing lows sit between A and B, **L** is the lowest; a tie goes to the earlier one.
5. Each B that stays at or below A, with no candle between A and B strictly above A, is its own failure swing once the displacement through L forms.

## Bullish failure swing (W)

The mirror: A is a swing low, B is a later swing low at or above A's low, and L is the highest swing high between A and B. Displacement is bullish and goes through L upward.

## Displacement

A fair value gap in the failure swing's direction, or a merged chain of imbalances (the chain rule of the [generalized breaker](generalized-breaker.md) chain variant), whose zone contains L, edge included.

- Only members starting at or after B are used, and the suffix must contain at least one fair value gap. Candle 1 of the displacement may be B's candle, not an earlier one.
- The confirmation candle is candle 3 of a single fair value gap, or the last candle of the chain.
- The earliest qualifying displacement confirms.
- B must already be confirmed by the confirmation candle.

## Candle limit

The confirmation candle is at most `max_confirm` candles after A (default 60, a parameter choice): confirmation index <= A index + max_confirm.

## Zone

From L up to B's high (bullish: from B's low up to L).

Patterns with A, L and B but no qualifying displacement in time are returned separately as unconfirmed.

## Not included

The mitigation block candle itself, entries, stops and targets.

## Code

`ict_blocks/generalized_failure_swing.py`: `failure_swings(candles, tick=None, max_confirm=60, step=None)`, `patterns(candles, tick=None)`.
