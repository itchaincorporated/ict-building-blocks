English | [中文](zh-CN/market-structure-shift.md) | [日本語](ja/market-structure-shift.md) | [Русский](ru/market-structure-shift.md)

# Market Structure Shift (MSS)

Concept popularized by ICT: a decisive move that breaks a recent swing in the opposite direction, often after liquidity has been taken. ICT describes the close beyond the swing as preferred; this library requires it, and also requires a liquidity sweep first. The bullish case is written out; the bearish case is the mirror.

![Market structure shift schematic](../images/market-structure-shift.png)

## 1. Sweep (required)

Price must first trade strictly beyond a resting level, using the levels, sweep and session rules of [breaker-block](breaker-block.md) (last 3 monthly, 12 weekly and 20 daily completed candles; first overnight and first regular-hours sweep of each level). A swept low can start a bullish MSS; a swept high a bearish one. The sweeping candle is candle 0.

## 2. Swing broken

The most recent swing high (bearish: swing low), per [swing-points](swing-points.md), confirmed before the sweeping candle.

## 3. Break

The first candle after the sweep whose **body closes strictly beyond** the swing: above the swing high (bullish) or below the swing low (bearish). A wick through, or a close exactly at the swing, does not count. The break must come within `max_break` candles after the sweep (default 20, a parameter choice). The same candle must also trade strictly back beyond every swept level.

## 4. Fair value gap flag

Not required. The output records whether the move left a same-direction [fair value gap](fair-value-gap.md) with candle 1 at or after the sweep and candle 2 at or before the breaking candle.

## Output

One record per MSS: direction, sweep, broken swing, breaking candle and the FVG flag. These are detections, not trade signals.

## Not included

A separate displacement measure, swing ranking, retest, invalidation after the break, entries, stops and targets.

## Code

`ict_blocks/market_structure_shift.py`: `market_structure_shifts(candles, htf, tick=None, max_break=20, prior_bars=())`.
