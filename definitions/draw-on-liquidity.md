English | [中文](zh-CN/draw-on-liquidity.md) | [日本語](ja/draw-on-liquidity.md) | [Русский](ru/draw-on-liquidity.md)

# Draw on Liquidity (DOL)

Concept popularized by ICT: a resting pool of liquidity that price may be drawn toward. ICT treats the choice of draw as a judgement call; this page lists measurable candidates instead and never picks one.

The output is lists of draws. It does not use a directional bias.

![Draw on liquidity schematic](../images/draw-on-liquidity.png)

## 1. Trading day and timing

A day is the futures trading day, 18:00 to 17:00 New York time. Draws are computed as of the previous day's close (17:00). During the day each draw is marked reached, with its time, when price reaches it; the list is not recomputed intraday.

## 2. Candidate draws

- Every resting level of [liquidity](liquidity.md).
- Unfilled [fair value gaps](fair-value-gap.md) on the chart timeframe (combined zone) that price has not traded into yet, formed within the last 60 trading days (parameter choice).
- Opening prices: the midnight (00:00 New York) open and the 09:30 open of the day.
- Opening gaps: the new-day opening gap (previous daily close to the 18:00 open) and the new-week opening gap (Friday close to Sunday open), as zones, if untouched before the day starts.

## 3. Terminal draws

- Candidates: previous day's, week's and month's highs and lows, and older untaken weekly swing highs and lows.
- On each side of the current price, the nearest untaken candidate is that side's terminal draw. When both sides have one, both are returned with their distances, and the nearer is flagged `likely_first`. Equal distances flag neither. Terminal draws have no distance limit.

## 4. Intermediate draws

- Every other candidate is intermediate. It must lie between the current price and that side's terminal draw (if that side has none, only the reachable test applies).
- **Reachable:** its distance from the current price is at most the average daily range of the last 30 trading days (parameter choice), measured to the near edge of a zone.
- A draw's direction comes only from its position relative to price.

## 5. Reached

- A high or low: when price trades strictly beyond it.
- An FVG or gap: on the first trade into it, past its near edge.
- An opening price: on a touch. The midnight open counts as reached only on a touch during regular hours (09:30 to 16:00 New York time).
- Once reached, it stays reached, with its time.

## 6. Output

One record per day: reference price, ADR, terminal draws above and below, and the ladder of intermediate draws, each with price or zone, type, timeframe, distance, reached flag and reached time.

## Implementation choices

- "Current price" is the close of the last chart candle before the day starts.
- A level on the wrong side of the current price is skipped.
- A previous week's swing counts only if no later completed week, and no day since, traded beyond it.
- The chart timeframe must be intraday.

## Not included

Bias, which draw to use, entries, confirmation rules, stops, and what happens after a draw is reached.

## Code

`ict_blocks/draw_on_liquidity.py`: `draw_on_liquidity(...)`.
