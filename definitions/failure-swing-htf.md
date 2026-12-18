English | [中文](zh-CN/failure-swing-htf.md) | [日本語](ja/failure-swing-htf.md) | [Русский](ru/failure-swing-htf.md)

# Failure Swing at a Higher-Timeframe Level

Everything on [generalized-failure-swing](generalized-failure-swing.md) applies (A, L, B, displacement, candle limit, zone). This version adds a monthly, weekly or daily level at A and a minimum height for B. The bearish case is written out; the bullish case is the mirror.

![HTF failure swing schematic](../images/failure-swing-htf.png)

## 1. Levels

The highs and lows of the last 3 monthly, 12 weekly and 20 daily completed candles, counted back from A's candle, while still resting, as in sections 1 and 3 of [order-block-2016](order-block-2016.md). Old highs can start a bearish failure swing; old lows a bullish one.

## 2. A reaches the level

A's candle must reach a resting old high: its high is at or above the level (bullish: its low at or below an old low). Both trading through and just touching count. This differs from the breaker and the 2016 order block, where a touch is not a sweep.

## 3. B's height

B's high must be at or above the midpoint between A's high and L, and at or below A's high (bullish: B's low at or below the midpoint between A's low and L, and at or above A's low). The midpoint is not rounded to the tick.

## 4. Displacement

As on the generalized page: a bearish fair value gap, or a merged chain of imbalances, whose zone contains L, edge included, after B and at most 60 candles after A by default.

## Interpretation choices

- A level is consumed for everything after the first regular-hours candle that trades strictly beyond it. An overnight (ETH) trade strictly beyond it consumes it only for later ETH candles. A touch never consumes a level.
- A is checked on A's own candle (the first candle of a collapsed equal-high run).
- If A reaches several levels, all are listed.

## Code

`ict_blocks/failure_swing_htf.py`: `failure_swings_htf(candles, htf, tick=None, max_confirm=60, step=None, prior_bars=())`.
