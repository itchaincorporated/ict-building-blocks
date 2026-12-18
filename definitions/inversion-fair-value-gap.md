English | [中文](zh-CN/inversion-fair-value-gap.md) | [日本語](ja/inversion-fair-value-gap.md) | [Русский](ru/inversion-fair-value-gap.md)

# Inversion Fair Value Gap (IFVG)

Concept popularized by ICT. ICT uses the idea of a broken fair value gap acting the other way without publishing an exact rule, so the rules below are choices of this library.

An inversion fair value gap is a fair value gap that price has closed through. After that close, the same zone is treated as acting in the opposite direction. The bearish IFVG (from a bullish FVG) is written out; the bullish IFVG is the mirror.

![Inversion fair value gap schematic](../images/inversion-fair-value-gap.png)

## Source gap

A [fair value gap](fair-value-gap.md), using its combined zone (including any same-direction volume-imbalance extension). A bullish FVG can only become a bearish IFVG, and a bearish FVG only a bullish IFVG.

## Inversion

- A bullish FVG inverts at the first later candle whose **close is strictly below the zone's low edge**. That candle is the inversion candle.
- Mirror: a bearish FVG inverts at the first close strictly above its high edge.
- A wick beyond the edge with a close back inside, or at the edge, does not invert.
- Earlier partial fills are allowed.
- The inversion candle must come within `max_invert` candles after candle 3 (default 30, a parameter choice), counting the candle after candle 3 as 1.
- A close after a session or weekend break counts. No displacement is required.

## Zone

The whole original combined zone, unchanged by earlier partial fills. Its midpoint (consequent encroachment, CE) is marked.

## Retests

From the candle after the inversion candle, every candle whose wick enters the zone is a retest. For a bearish IFVG, the high must be strictly above the zone's low edge; for a bullish IFVG, the low must be strictly below the zone's high edge. Consecutive candles inside the zone form one retest, reported at its first candle. A touch on the invalidating candle counts.

## Invalidation and expiry

- **Bearish IFVG:** invalidated when a later candle trades strictly above the highest high from candle 3 of the FVG through the inversion candle (both included).
- **Bullish IFVG:** invalidated when a later candle trades strictly below the lowest low over the same span.
- An invalidated IFVG stays in the output with state `invalidated` and its time.
- An IFVG not invalidated within `lookback` candles after the inversion (default 120, a parameter choice) is returned with state `expired`. It is kept rather than dropped so that later candles cannot change whether it existed at its inversion. An invalidation or retest after expiry is not recorded.

## Not included

Entries, stops, targets, first-touch filtering and displacement requirements.

## Code

`ict_blocks/inversion_fair_value_gap.py`: `inversion_fair_value_gaps(candles, tick=None, step=None, max_invert=30, lookback=120)`.
