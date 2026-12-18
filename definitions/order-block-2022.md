English | [中文](zh-CN/order-block-2022.md) | [日本語](ja/order-block-2022.md) | [Русский](ru/order-block-2022.md)

# Order Block, 2022 Variant

Concept popularized by ICT, who describes this order block as a change in the state of delivery. The exact rules below are choices of this library. This variant needs no liquidity sweep. The bullish case is written out; the bearish case is the mirror.

![2022 order block schematic](../images/order-block-2022.png)

It also confirms when candle 2 of the gap closes beyond the zone and candle 3 closes back inside:

![2022 order block, candle 2 close](../images/order-block-2022-candle2.png)

## Rules

1. **Run.** A maximal sequence of consecutive candles that all close in the same direction. A doji (close equal to open) ends a run. One candle can be a run.
2. **Type.** A down-close run is a potential bullish order block; an up-close run is a potential bearish order block.
3. **Zone.** The combined bodies of the run, wicks excluded. Bullish: lowest close to highest open. Bearish: lowest open to highest close. The mean threshold is the midpoint.
4. **Delivery flip.** After the run ends, the first candle whose **close** is beyond the open of the run's first candle (above it for bullish, below it for bearish). A wick alone does not count.
5. **Confirming fair value gap.** A same-direction [fair value gap](fair-value-gap.md) where:
   - candle 1 of the gap is the run's first candle or any later candle;
   - candle 1's wick-to-wick range touches the zone (an edge touch counts);
   - candle 2 or candle 3 closes strictly beyond the zone (above it for bullish, below it for bearish), and that candle comes after the run's last candle;
   - candle 3 comes after the run's last candle.
6. **Confirmation.** The later of the flip candle and the gap's candle 3. The earliest qualifying gap is used.
7. **Distance cap.** Confirmation must be at most `max_distance` candles (default 30, a parameter choice) after the run's last candle.
8. **Separate blocks.** Every run is its own block, even when one gap confirms several runs. Overlapping blocks are all kept.

## Note

Because candle 2 or 3 of the gap must close beyond the zone, and the zone contains the run's first open, the flip has already happened by the time the gap's candle 3 closes. The confirmation candle is therefore always the gap's candle 3; the flip is reported but never delays it.

## Not included

Failed-block rules, structure-shift requirements, freshness, fill rules, entries, stops and targets.

## Code

`ict_blocks/order_block_2022.py`: `order_blocks_2022(candles, tick=None, step=None, max_distance=30)`.
