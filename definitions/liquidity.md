English | [中文](zh-CN/liquidity.md) | [日本語](ja/liquidity.md) | [Русский](ru/liquidity.md)

# Liquidity

Concept popularized by ICT: resting orders such as buy stops above old highs (buy-side liquidity) and sell stops below old lows (sell-side liquidity). ICT also names equal highs and lows, round numbers and trendlines as sources.

Liquidity here is a **list of resting levels, not a pattern**. Which level price is drawn toward is covered separately in [draw-on-liquidity](draw-on-liquidity.md).

![Liquidity schematic](../images/liquidity.png)

## 1. A level

Each level has a price, a side, a source and the time it became a level. A high is buy-side liquidity; a low is sell-side liquidity.

## 2. Sources

- **Higher-timeframe candles:** every high and low of the last 3 monthly, 12 weekly and 20 daily completed session candles (session 18:00 to 17:00 New York time), as in [order-block-2016](order-block-2016.md). A level exists once its candle has completed. The last completed daily and weekly candles are labelled prior day / prior week.
- **Order-flow swings:** every confirmed swing high and low ([swing-points](swing-points.md)) on the order-flow timeframe, within the last 120 candles of that timeframe. A swing becomes a level once confirmed. Default pairing of execution timeframe to order-flow timeframe: 4h -> monthly, 1h -> weekly, 15m -> daily, 5m -> 4h, 1m -> both 4h and 1h. When two order-flow timeframes apply, both sets of swings are listed, each tagged with its timeframe. A caller may name the order-flow timeframe explicitly.
- **Sessions:** the high and low of each completed session, New York time: Asia 18:00-02:00, London 02:00-08:00, NY Pre 08:00-09:30, NY AM 09:30-12:00, NY Lunch 12:00-13:30, NY PM 13:30-17:00. Start inclusive, end exclusive. A session level exists once its window has ended.
- **Time cycles:** the high and low of completed time cycles, with the boundaries used by [smt-divergence](smt-divergence.md). 90-minute cycles (starting 01:00 New York time): every completed cycle of the current session and the session before. 4-hour cycles (from 18:00) and 6-hour cycles (from 18:00): the two most recent completed.
- **Equal highs and lows:** every live cluster from [equal-highs-lows](equal-highs-lows.md) as its own level, priced at the cluster's extreme member.

The lookback counts, session windows, cycle lengths and number of cycles kept are parameter choices.

## 3. Resting and swept

A level is swept when price on the execution timeframe trades strictly beyond it after it became a level. The candle may close beyond or back inside. The first sweep consumes the level, whether it happens overnight or in regular hours, and is marked with its session. A cluster is swept when price trades strictly beyond its level; its state is tracked separately from its members.

Every level is reported with its state (`resting` or `swept`) and sweep time. A swept level is kept, not deleted, but only unswept levels count as liquidity. A level that leaves its lookback without being swept has expired and is no longer tracked.

As-of lists: pass `as_of=t` to `liquidity()`, or use `liquidity_at(...)` / `resting_at(...)`, to get only what was known at time `t`.

## Known limitation

The execution (chart) timeframe must be intraday, 1 minute up to 4 hours. Daily and higher raise `ValueError`.

## Not included

Round numbers, which level to use, and order placement. Trendline liquidity has its own page: [trendline-liquidity](trendline-liquidity.md).

## Code

`ict_blocks/liquidity.py`: `liquidity(...)`, `liquidity_at(...)`, `resting_at(...)`, `order_flow_timeframes(execution)`.
