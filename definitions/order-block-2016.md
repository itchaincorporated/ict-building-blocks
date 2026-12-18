English | [中文](zh-CN/order-block-2016.md) | [日本語](ja/order-block-2016.md) | [Русский](ru/order-block-2016.md)

# Order Block, 2016 Variant

Concept popularized by ICT. In this earlier formulation a bullish order block is the lowest down-close candle or run before a move up that takes out an old low (bearish: mirror). The exact, code-checkable rules below are choices of this library.

The bullish case is written out; the bearish case is the mirror.

![Order block 2016 schematic](../images/order-block-2016.png)

## 1. Levels

Levels are every high and low of the last 3 monthly, last 12 weekly and last 20 daily **completed** candles, counted back from the sweeping candle. A level counts while it is still resting (not yet traded through).

- Daily candle: the futures session, 18:00 to 17:00 New York time.
- Weekly candle: Sunday 18:00 to Friday 17:00 New York time.
- Monthly candle: the exchange's monthly bar.
- No levels come from lower-timeframe candles.

## 2. Sweep

A level is swept when a candle on the chart timeframe trades strictly beyond it. The candle may close beyond the level or back inside it. A candle cannot sweep a level formed in the same candle. A sweep of an old low can start a bullish order block; a sweep of an old high can start a bearish one.

## 3. Overnight and regular-hours sweeps

Electronic hours (ETH) are candles opening from 18:00 to 09:30 New York time. Regular hours (RTH) are candles opening from 09:30 to 17:00.

- The first ETH sweep of a level is marked and does not consume the level for regular hours.
- The first RTH sweep is also marked, and it consumes the level. After it, nothing later counts for that level.
- Only the first sweep in each of the two sessions is marked.

## 4. Candidate run

The last run of down-close candles (bullish) or up-close candles (bearish) strictly before the sweeping candle. A run is a maximal sequence of same-direction closes; a doji (close equal to open) ends it; one candle counts as a run. The run need not be next to the sweeping candle.

- Weekly and monthly charts: the order block is a single candle (`single_candle=True`).
- Daily and lower charts: the order block can be the whole run.

## 5. Pick

If several candidates qualify, the one with the lowest low wins (bullish) or the highest high (bearish). A tie goes to the larger body.

## 6. Zone and mean threshold

The zone uses bodies only.

- Bullish: from the lowest close to the highest open of the run.
- Bearish: from the lowest open to the highest close of the run.
- Mean threshold: the midpoint of the zone.

## 7. Confirmation

A later candle's wick trades above the run's high (bullish) or below the run's low (bearish), within `max_confirm` candles (default 10), counting the sweeping candle as 0. The same candle must also trade strictly back beyond every level the sweeping candle swept (above the swept lows for bullish, below the swept highs for bearish); a touch does not count. A sweep that is never confirmed is not an order block.

## Notes

- Prices are compared on the tick grid when `tick` is passed.
- Optional `prior_bars` (finer bars from before the chart starts) are used only to decide whether a level was already taken out.

## Not included

Imbalance, structure shift, freshness, entries, stops and targets.

## Code

`ict_blocks/order_block_2016.py`: `order_blocks_2016(candles, htf, tick=None, max_confirm=10, single_candle=False, prior_bars=())`.
