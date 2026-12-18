English | [中文](zh-CN/change-in-state-of-delivery.md) | [日本語](ja/change-in-state-of-delivery.md) | [Русский](ru/change-in-state-of-delivery.md)

# Change in State of Delivery (CISD)

Concept popularized by ICT, who describes it within order block teaching: a series of same-direction candles begins at the open of its first candle, and when price trades back through that opening price, the state of delivery has changed. This library also requires a liquidity sweep first. The bullish case is written out; the bearish case is the mirror.

![Change in state of delivery schematic](../images/change-in-state-of-delivery.png)

## 1. Sweep (required)

As for the [market structure shift](market-structure-shift.md): price trades strictly beyond a resting monthly, weekly or daily level. The sweeping candle is candle 0.

## 2. Run

The last run of consecutive down-close candles (bearish: up-close) at or before the sweeping candle. A doji or opposite close ends a run. The run must end within `max_lookback` candles (default 20) before the sweep, or on the sweeping candle. The run is extended backward only.

## 3. Level

The opening price of the run's first candle.

## 4. Trigger

The first candle after the sweep, within `max_trigger` candles (default 20), that **trades** strictly beyond the level (a wick counts; a touch does not) and, in the same candle, trades strictly back beyond every swept level.

This differs from the market structure shift, which needs a close beyond a swing.

## 5. Fair value gap flag

Not required; recorded as for the market structure shift.

## Output

One record per CISD: direction, sweep, run (first candle, its open, its time), trigger candle and the FVG flag.

## Not included

The order block zone, retest, invalidation, entries, stops and targets.

## Code

`ict_blocks/change_in_state_of_delivery.py`: `changes_in_state_of_delivery(...)`.
