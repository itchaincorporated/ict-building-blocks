English | [中文](zh-CN/equal-highs-lows.md) | [日本語](ja/equal-highs-lows.md) | [Русский](ru/equal-highs-lows.md)

# Equal Highs and Equal Lows

Concept popularized by ICT. ICT gives no numeric tolerance for "equal" or "relatively equal"; the tolerances below are parameter choices of this library. An exact match and a near match are treated the same way.

Two or more highs (or lows) of the same timeframe that sit close together, so the liquidity resting beyond them is concentrated at one price.

![Equal highs and lows schematic](../images/equal-highs-lows.png)

## Members

Members come from the liquidity levels and are grouped by timeframe:

- confirmed swing highs and lows on one timeframe, within the last 120 candles;
- highs and lows of the last 20 daily, 12 weekly and 3 monthly completed candles;
- highs and lows of completed sessions (the six session windows listed on [liquidity](liquidity.md)).

A chart uses the swing group of its own timeframe plus the daily, weekly, monthly and session groups. Below daily it also uses the 4h swing group; below 1h it also uses the 1h swing group. Each group is clustered on its own: there are no mixed clusters.

## Unswept members only

A member counts only while unswept. A later trade strictly beyond it sweeps it, and the first sweep consumes it. So relative equal highs exist only when the later high is equal to or lower than the earlier one (mirror for lows).

## Tolerance

Two members are close enough when they are within **10%** of the average range (high minus low) of the last **30** completed candles of the group's own timeframe, ending with the candle before the one that confirms the last member. The tolerance is rounded up to the next whole point. Session levels use **5%** of the average range of the last 30 completed daily candles, rounded up the same way.

- Monthly group: the last **6** completed monthly candles instead of 30; fewer than 6 means no monthly cluster.
- Other groups with fewer than 30 completed candles: average the completed candles that exist, with a minimum of **5**.

## Clustering

- Members are sorted from the most extreme price.
- A cluster is a run of members within the tolerance of its most extreme member.
- A cluster needs at least two different candles.
- When a grouping can be split more than one way, overlapping clusters are all valid.
- The cluster level is the highest member (lowest for lows).
- A cluster swept by the very first bar after it completes never rests as liquidity and is not reported.

## Expiry

A cluster stays live while at least two members are inside their lookback: 120 candles for swings, 20 daily / 12 weekly / 3 monthly candles for those groups. Session clusters stay live until swept. An expired cluster is no longer tracked.

## Output

One level per cluster: price, side, group, members, swept state, exists-from time and expiry.

## Known limitation

The chart timeframe must be intraday, 1 minute up to 4 hours.

## Code

`ict_blocks/equal_highs_lows.py`: `equal_highs_lows(candles, tf, htf, tick=None, prior_bars=(), series=None, as_of=None)`.
