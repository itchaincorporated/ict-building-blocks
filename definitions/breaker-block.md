English | [中文](zh-CN/breaker-block.md) | [日本語](ja/breaker-block.md) | [Русский](ru/breaker-block.md)

# Breaker Block

Concept popularized by ICT. A breaker forms when price takes liquidity beyond an old low (or high) and then breaks back through the swing that formed before that sweep. The exact rules below are choices of this library.

The bullish case is written out; the bearish case is the mirror.

![Breaker block schematic](../images/breaker-block.png)

## 1. Levels and sweep

Exactly as sections 1 to 3 of [order-block-2016](order-block-2016.md). A sweep of an old low can start a bullish breaker; a sweep of an old high can start a bearish one. The sweeping candle is candle 0.

## 2. Breaker swing

The most recent confirmed swing high (bearish: swing low), per [swing-points](swing-points.md), on the chart timeframe, that:

- comes before the sweeping candle;
- opens at or after the end of the swept level's source candle;
- is confirmed using only candles before the sweeping candle.

## 3. Breaker candle

The candle at that swing, whatever its close direction. There is no step back to an earlier swing.

## 4. Zone

The whole range of the breaker candle, low to high. The midpoint is the mean threshold.

## 5. Confirmation

A [fair value gap](fair-value-gap.md) in the breaker's direction whose zone (including any volume-imbalance extension) contains the breaker candle's high for a bullish breaker, or its low for a bearish one. An edge touch counts. Candle 2 or candle 3 of the gap must also trade strictly back beyond every level swept by the sweeping candle.

- Candle 1 of the gap may be the sweeping candle, but not an earlier candle.
- Candle 3 must come within `max_confirm` candles (default 60, a parameter choice) of the sweeping candle.
- The gap follows the time-gap rule of the fair value gap page.
- The earliest qualifying gap (by candle 3) confirms; its candle 3 is the confirming candle.
- A sweep with no such gap in time is not a breaker.

## Breaker vs order block

The breaker candle is the candle at the confirmed swing before the sweep. The 2016 order block is instead the last opposite-colour run before the sweep.

## Not included

Retest, freshness, invalidation, entries, stops and targets.

## Code

`ict_blocks/breaker.py`: `breakers(candles, htf, tick=None, max_confirm=60, prior_bars=(), step=None)`, and `sweeps(...)` for the level and sweep logic.
