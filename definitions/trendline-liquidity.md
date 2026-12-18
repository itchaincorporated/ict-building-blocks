English | [中文](zh-CN/trendline-liquidity.md) | [日本語](ja/trendline-liquidity.md) | [Русский](ru/trendline-liquidity.md)

# Trendline Liquidity

Concept popularized by ICT: a diagonal line drawn along swing lows or swing highs is treated as marking resting stop orders beyond it, rather than as support or resistance.


- **Bearish (sell-side):** a rising line of higher swing lows; sell stops rest beneath it. S1, the first swing, is the extreme of the line.
- **Bullish (buy-side):** a falling line of lower swing highs; buy stops rest above it.
- **Taken:** when price trades strictly beyond S1.

## Rules (bearish written out; bullish is the mirror)

1. At least `min_touches` confirmed swing lows (default 3) on the chart timeframe, from [swing-points](swing-points.md).
2. The touches are a contiguous run of those swings in order; no swing is skipped between S1 and Sn.
3. Each touch is strictly higher than the previous one (bullish: strictly lower).
4. Between consecutive touches Sa and Sb, no candle from the bar after Sa through Sb trades strictly below Sa (bullish: strictly above). Closing through the diagonal itself is allowed.
5. **Line fit:** the straight line through S1 and Sn in (bar index, price). Each intermediate touch must lie within `atr_mult * ATR(atr_period)` of the line at its bar (defaults 0.5 and 14). ATR is the simple average of true range over the last `atr_period` candles ending at Sn.
6. **Minimum length:** Sn is at least `min_length` candles after S1 (default 15).
7. **Taken:** the first candle after Sn whose range trades strictly beyond S1 (a wick is enough), reported as `taken_index` / `taken_time`, or `None`.

Overlapping windows that pass the rules are each reported.

All numeric defaults are parameter choices.

## Lines still resting at a bar

`unraided_trendline_liquidity(candles, at_index, ...)` returns the lines whose Sn is confirmed by `at_index` and whose S1 has not yet been traded beyond as of that bar.

## Not included

Entries, stops, targets and session filters.

## Code

`ict_blocks/trendline_liquidity.py`.
