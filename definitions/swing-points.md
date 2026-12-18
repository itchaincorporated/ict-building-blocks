English | [中文](zh-CN/swing-points.md) | [日本語](ja/swing-points.md) | [Русский](ru/swing-points.md)

# Swing High and Swing Low

Concept popularized by ICT. The equal-high/equal-low handling below is a rule choice of this library, because ICT gives no rule for ties.

A swing point is a local extreme of price. Swings are computed on the candles of one timeframe at a time; a swing on one timeframe does not change the swings of another.

![Swing points schematic](../images/swing-points.png)

## Swing high

1. Take the sequence of candle highs. Merge every run of adjacent candles whose highs are exactly equal into one element. The run may be any length, and the merged element keeps the time of the first candle of the run.
2. After merging, an element is a swing high when its high is strictly higher than the high of the element before it and strictly higher than the high of the element after it.

## Swing low

The mirror image: merge adjacent candles with exactly equal lows, keep the time of the first candle of the run, and call an element a swing low when its low is strictly lower than the lows of the elements before and after it.

## Rules and edge cases

- Only highs and lows are used (wicks count). Opens, closes and bodies are ignored.
- Highs and lows are merged independently.
- Equal highs separated by a lower high are not merged. If each of them is strictly higher than its own neighbours, both are swing highs at the same price.
- A swing is known only once the first candle of the next merged element has printed. The code reports this as `confirmed_index` / `confirmed_time`.
- The first and last candle of a series can never be a swing, because one neighbour is missing.
- "Exactly equal" is compared on the instrument's tick grid (for example 0.25) so floating-point noise cannot break it. Pass `tick` to enable this.

## Examples (highs)

| Highs | Swing high |
|---|---|
| 10, 12, 11 | the 12 |
| 10, 12, 12, 11 | one swing high, at the first 12 |
| 10, 12, 12, 13 | none (the run is followed by a higher candle) |
| 10, 12, 11, 12, 10 | two swing highs, both at 12 |

## Code

`ict_blocks/swing_points.py`: `swing_highs(candles, tick=None)`, `swing_lows(candles, tick=None)`.
