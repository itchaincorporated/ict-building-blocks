English | [中文](zh-CN/premium-discount.md) | [日本語](ja/premium-discount.md) | [Русский](ru/premium-discount.md)

# Premium and Discount

Concept popularized by ICT: within a price range, the upper half is premium and the lower half is discount, divided by equilibrium, the midpoint of the range. ICT does not fix which swings bound the range, so this page gives one exact rule.

![Premium and discount schematic](../images/premium-discount.png)

## 1. Swings

Confirmed swing highs and lows from [swing-points](swing-points.md) on the timeframe used.

## 2. The range

- **Weekly and monthly:** the most recent confirmed swing high and the most recent confirmed swing low (`lookback=None`).
- **Daily:** a lookback of 20, 40 or 60 daily candles. Within it, the highest confirmed swing high and the lowest confirmed swing low.
- **1h and 4h:** a lookback of 120 candles, same extreme-pair rule.
- The window is the last N completed candles, ending with the latest one. A swing counts if its candle is inside the window and it is confirmed by the latest candle. If two swings share the extreme price, the earlier one is used.
- Below 1h: not defined.
- The lookbacks are parameter choices.

## 3. Equilibrium (EQ)

`EQ = (range high + range low) / 2`.

## 4. Premium and discount

Premium is strictly above EQ, up to the range high. Discount is strictly below EQ, down to the range low. EQ itself is neither. A price beyond the range is still classified: above the high is premium, below the low is discount, with depth above 1.

## 5. When the range changes

The range is recomputed on each new candle, when a new swing forms inside the window, and when an old swing leaves the window.

## Code

`ict_blocks/premium_discount.py`: `dealing_range(candles, lookback=None, tick=None)` returns high, low and EQ (or `None`); `classify(price, range, tick=None)` returns premium, discount or eq, with a depth (0 at EQ, 1 at the range end).
