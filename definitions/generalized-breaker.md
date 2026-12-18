English | [中文](zh-CN/generalized-breaker.md) | [日本語](ja/generalized-breaker.md) | [Русский](ru/generalized-breaker.md)

# Generalized Breaker

A library variant of the [breaker block](breaker-block.md) that does not require a sweep of a monthly, weekly or daily level. Instead, an earlier swing on the chart timeframe is the swing that gets raided.

![Generalized breaker schematic](../images/generalized-breaker.png)

Swings are the confirmed swings of [swing-points](swing-points.md) on the chart timeframe. A candle level with a swing does not count as trading beyond it.

## The leg

**Bullish**

1. A swing low is identified. It is the swing that gets raided (step 1).
2. One or more swing highs form after it. Each swing high with no candle between it and the step-1 swing low trading strictly below that swing low is a candidate breaker candle (step 2). The step-2 candle itself may be the candle that raids the step-1 swing.
3. Price trades strictly below the step-1 swing low, on the step-2 candle or later. This is the raid (the leg).
4. Later, price trades above the step-2 swing high with displacement: a bullish [fair value gap](fair-value-gap.md) whose zone contains that swing high (see Confirmation).
5. Each intact step-2 swing high is its own breaker once the displacement above it forms.

If a candle strictly between the step-1 swing low and a step-2 swing high trades strictly below the swing low, that pair is not a breaker.

**Bearish**

1. A swing high is identified (step 1).
2. One or more swing lows form after it, each with no candle between it and the step-1 swing high trading strictly above that swing high (step 2).
3. Price trades strictly above the step-1 swing high, on the step-2 candle or later (the raid).
4. Later, price trades below the step-2 swing low with displacement: a bearish fair value gap whose zone contains that swing low.
5. Each intact step-2 swing low is its own breaker.

## Breaker candle and zone

The breaker candle is the step-2 swing candle, any close direction. The zone is its whole range, low to high; the midpoint is the mean threshold.

## Confirmation

A fair value gap in the breaker's direction whose zone (including any volume-imbalance extension) contains the breaker candle's high (bullish) or low (bearish). An edge touch counts.

- Candle 1 of the gap may be the leg candle, but not an earlier candle.
- Candle 3 must fall within `max_confirm` candles of the step-1 swing, counting both ends (default 60, a parameter choice): candle 3 index <= step-1 index + max_confirm - 1.
- The gap follows the time-gap rule of the fair value gap page.
- **Extreme intact** (parameter choice): no candle after the breaker candle and before candle 1 of the gap trades strictly above the breaker candle's high (bearish: strictly below its low).
- The earliest qualifying gap confirms.
- The step-2 swing must already be confirmed by the confirming candle.

Pairs that have a leg but no qualifying gap are returned separately as unconfirmed.

## Merged-chain confirmation variant

`ict_blocks/generalized_breaker_chain_confirm.py` confirms with a **merged chain of imbalances** instead of a single fair value gap. The chain joins fair value gaps (with their volume-imbalance extension) and volume imbalances when they share a direction, touch or sit on adjacent candles, have no opposite-direction gap starting inside the window, and have no opposite-colour candle between members (a doji is not opposite). The chain zone runs from the lowest bottom to the highest top of its members. After the leg, only members starting at or after the leg are used, and the suffix must contain at least one fair value gap. The breaker is confirmed at the first moment the suffix zone contains the breaker extreme, on the suffix's last candle, within the same candle limit. The raid-first and extreme-intact rules apply as above. The failure swing detectors use the same chain rule for their displacement.

## Not included

Retest, freshness, invalidation, entries, stops and targets.

## Code

`ict_blocks/generalized_breaker.py`: `generalized_breakers(candles, tick=None, max_confirm=60, step=None)`.
`ict_blocks/generalized_breaker_chain_confirm.py`: `generalized_breakers_chain_confirm(...)`.
