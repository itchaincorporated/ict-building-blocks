English | [中文](zh-CN/fair-value-gap.md) | [日本語](ja/fair-value-gap.md) | [Русский](ru/fair-value-gap.md)

# Fair Value Gap (FVG)

Concept popularized by ICT. The rules for ties, time gaps, fills and the volume-imbalance extension below are choices of this library.

A fair value gap is a three-candle pattern where the wicks of the first and third candles do not overlap, leaving a price range that the middle candle crossed in one direction. It is found on the candles of one timeframe at a time.

![Fair value gap schematic](../images/fair-value-gap.png)

Candle colour does not matter:

![FVG colour combinations](../images/fvg-colours.png)

## Pattern

Three consecutive candles: candle 1, candle 2, candle 3.

- **Bullish FVG:** the low of candle 3 is strictly above the high of candle 1. The zone runs from the high of candle 1 up to the low of candle 3.
- **Bearish FVG:** the high of candle 3 is strictly below the low of candle 1. The zone runs from the high of candle 3 up to the low of candle 1.

## Rules

- Wicks only: highs and lows are compared. Candle 2's own range does not matter.
- An exact tie (candle 3's low equal to candle 1's high, or the mirror) is not a gap. Comparisons use the tick grid when `tick` is passed.
- No minimum size; a one-tick gap counts.
- **Time gaps, intraday only:** pass `step` (seconds per candle). Below the daily timeframe, neighbouring candles must be exactly `step` apart, except that missing time that lies entirely inside the exchange's daily maintenance break (17:00 to 18:00 New York time, same calendar day) is ignored, so a gap across that break still counts. A gap across a weekend, a holiday or any other missing time is not an FVG. On daily and higher timeframes (`step` of 86400 or more, or no `step`) there is no time-gap check.
- The gap is stamped with the time of candle 2 and exists once candle 3 has closed.
- The midpoint is halfway between the two edges of the zone.
- Gaps are found independently, so one candle can belong to more than one gap.

## Extension by a volume imbalance

The wick gap is the **core zone**. When the candles include opens, a same-direction [volume imbalance](volume-imbalance.md) between the gap's own candles extends it.

- Only a VI in the FVG's direction counts: a bullish VI for a bullish FVG, a bearish VI for a bearish FVG.
- The VI may sit between candles 1 and 2, between candles 2 and 3, or both.
- The zone becomes the combined span of the core zone and those VIs, from the lowest bottom to the highest top, even if a VI does not touch the core zone.
- A VI alone never creates an FVG.
- The midpoint, the fill events and `unfilled_slice` use the combined zone. The core edges are kept as `core_bottom`, `core_top` and `core_mid`; the extending VIs are `vi_12` and `vi_23`.

Worked example (bullish): candle 1 O 100 H 104 L 99 C 103; candle 2 O 105 H 113 L 104.5 C 112; candle 3 O 114 H 119 L 109 C 118. The core zone is 104 to 109 (midpoint 106.5). The VI between candles 1 and 2 is 103 to 105, and the VI between candles 2 and 3 is 112 to 114. The combined zone is **103 to 114**, midpoint **108.5**.

## Fill events

The library does not choose one fill rule. From candle 4 onward it reports three separate events:

1. `first_wick_in`: the first candle whose wick enters the zone (touching the near edge does not count).
2. `wick_through`: the first candle whose wick reaches the far edge.
3. `close_through`: the first candle whose close is beyond the far edge.

The events are searched only in the `max_after` candles after candle 3 (default 60, a parameter choice; `None` means no cap). An event not found stays `None`.

`unfilled_slice(gap, candles, as_of_index, by)` returns the part of the zone still unfilled after a chosen candle, measured `by="wick"` or `by="close"`, or `None` if nothing is left.

## Not included

Entries, stops, targets, and time-of-day sub-classes of the FVG. The inversion of an FVG is on [inversion-fair-value-gap](inversion-fair-value-gap.md).

## Code

`ict_blocks/fair_value_gap.py`: `fair_value_gaps(candles, tick=None, step=None, max_after=60)`, `unfilled_slice(...)`.
