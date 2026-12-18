English | [中文](zh-CN/order-block-combined.md) | [日本語](ja/order-block-combined.md) | [Русский](ru/order-block-combined.md)

# Order Block, Combined 2016 + 2022

A library variant that takes the location rule of the [2016 order block](order-block-2016.md) (a run before a liquidity sweep) and the confirmation rule of the [2022 order block](order-block-2022.md) (delivery flip plus confirming fair value gap). The bullish case is written out; the bearish case is the mirror.

![Combined order block schematic](../images/order-block-combined.png)

![Combined order block, candle 2 close](../images/order-block-combined-candle2.png)

## 1. Levels, sweep and sessions

Exactly as sections 1 to 3 of [order-block-2016](order-block-2016.md).

## 2. Candidate run and pick

Exactly as sections 4 and 5 of [order-block-2016](order-block-2016.md): the last same-colour run strictly before the sweeping candle.

## 3. Zone

The combined bodies of the run. The midpoint is the mean threshold.

## 4. Delivery flip

The first candle after the run that closes above the run's first open (bullish), or below it (bearish).

## 5. Confirming fair value gap

A same-direction [fair value gap](fair-value-gap.md) whose candle 1 is at or after the run's first candle and whose wick range touches the zone. Candle 2 or candle 3 must close strictly beyond the zone, and that candle must come after the run and after the sweeping candle. Candle 3 must come after the run and after the sweeping candle.

## 6. Confirmation

The later of the flip and the gap's candle 3, within `max_confirm` candles (default 20, a parameter choice) of the sweeping candle, counted as candle 0. The confirming candle must also trade strictly back beyond every swept level; a touch does not count. If it does not, a later qualifying gap may confirm. A sweep that does not confirm in time is not a block.

## Difference from the 2022 variant

The run stops strictly before the sweeping candle, as in 2016. The 2022 variant keeps the sweeping candle in the run when it closes in the same direction.

## Not included

Structure shift, freshness, entries, stops and targets.

## Code

`ict_blocks/order_block_combined.py`: `order_blocks_combined(...)`. It returns `(blocks, unconfirmed)`.
