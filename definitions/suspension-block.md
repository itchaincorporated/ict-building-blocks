English | [中文](zh-CN/suspension-block.md) | [日本語](ja/suspension-block.md) | [Русский](ru/suspension-block.md)

# Suspension Block (SB)

A term used by ICT in recent lecture videos, which do not state an exact rule. Every rule below is a choice of this library.

A suspension block is a short run of candles bounded by a same-direction volume imbalance on each side. The bullish case is written out; the bearish case is the mirror.

![Suspension block schematic](../images/suspension-block.png)

## Pattern

- The block is 1 to `max_candles` consecutive candles (default 5, a parameter choice).
- **Bullish:** a bullish [volume imbalance](volume-imbalance.md) sits just below the block (between the candle before the block and the block's first candle), and a bullish VI sits just above it (between the block's last candle and the next candle, the exit candle).
- **Bearish:** the mirror, with both VIs bearish.
- The lower VI lies wholly at or below the upper VI. If the two gaps overlap or swap places, it is not an SB.
- No VI of either direction lies between the block's own candles.
- Both VIs follow the volume-imbalance rules, including the intraday time-gap rule.
- It exists once the exit candle has closed.

## Zone

From the outer edge of the lower VI to the outer edge of the upper VI. The midpoint (CE) is marked.

## Invalidation

A later candle that closes strictly beyond the far side of the zone: below the zone low for a bullish SB, above the zone high for a bearish SB. A wick beyond, or a close at the edge, does not invalidate. There is no expiry.

## Retests

From the candle after the exit candle, every candle whose wick enters the zone (bullish: low strictly below the zone high; bearish: high strictly above the zone low). Consecutive candles inside the zone form one retest. A touch on the invalidating candle counts; nothing after it is reported.

## Not included

Entries, octant or quadrant levels, and carrying a higher-timeframe block onto lower timeframes.

## Code

`ict_blocks/suspension_block.py`: `suspension_blocks(candles, tick=None, step=None, max_candles=5)`.
