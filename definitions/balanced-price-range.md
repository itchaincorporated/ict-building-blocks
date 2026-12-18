English | [中文](zh-CN/balanced-price-range.md) | [日本語](ja/balanced-price-range.md) | [Русский](ru/balanced-price-range.md)

# Balanced Price Range (BPR)

Concept from ICT (Inner Circle Trader): a balanced price range is the area where a bullish fair value gap and a bearish fair value gap overlap. ICT does not publish one exact mechanical rule for pairing the two gaps, so the pairing, distance and invalidation rules below are choices of this library.

A balanced price range is a price zone, not a direction: it is the part of the range that both an up-move gap and a down-move gap left open, one after the other.

![Balanced price range schematic](../images/balanced-price-range.png)

## Source gaps

Two [fair value gaps](fair-value-gap.md) on the same candles, using each gap's combined zone (including any same-direction volume-imbalance extension when the candles include the open). Pass `core=True` to the detector to use the wick-only core zone of each gap instead.

## Pairing

- Exactly one of the two gaps is bullish and the other is bearish. Two gaps in the same direction never form a BPR.
- **Order:** the *earlier* gap is the one whose candle 3 closes first. The *later* gap is the other one. Either direction can come first.
- **No shared candle:** candle 1 of the later gap must come after candle 3 of the earlier gap. Two gaps built from overlapping candle triples are not paired.
- **Distance:** candle 3 of the later gap must be at most `max_bars` candles after candle 3 of the earlier gap (default 20, a parameter choice). Pass `max_bars=None` for no limit.
- Every pair that meets these conditions and overlaps is reported. One gap can take part in several BPRs.

## Overlap (the BPR zone)

- **Bottom** = the higher of the two gap bottoms. **Top** = the lower of the two gap tops.
- The top must be **strictly above** the bottom (on the tick grid when `tick` is given). Two zones that only touch at one price do not overlap and form no BPR.
- The BPR zone is bottom to top. Its midpoint is (bottom + top) / 2.

## Existence

The BPR exists once candle 3 of the later gap has closed. It is stamped with that candle. Nothing after that candle is needed to decide whether the BPR exists (zero lookahead).

## States

From the candle after the later gap's candle 3 onward:

- **Active:** no later candle has closed strictly outside the zone.
- **Invalidated:** the first later candle whose **close is strictly below the bottom or strictly above the top**. The side (`below` or `above`) and the candle are recorded.
- A wick outside the zone with a close back inside it, and a close exactly at an edge, do not invalidate.
- `first_wick_in`: the first later candle, while the BPR is active (including the invalidating candle), whose range overlaps the inside of the zone: for a zone that price approaches from above, the low must be strictly below the top; from below, the high must be strictly above the bottom. A touch exactly at an edge does not count.

An invalidated BPR stays in the output with state `invalidated` and the time of the invalidation.

## Worked example (bearish gap first)

| Candle | High | Low |
|---|---|---|
| 1 | 113 | 110 |
| 2 | 110.5 | 104 |
| 3 | 105 | 100 |
| 4 | 103 | 100.5 |
| 5 | 107 | 102.5 |
| 6 | 108.5 | 106 |

- Candles 1–3: candle 3's high (105) is below candle 1's low (110), so a **bearish FVG** from 105 to 110.
- Candles 4–6: candle 6's low (106) is above candle 4's high (103), so a **bullish FVG** from 103 to 106. Its candle 1 is candle 4, after candle 3 of the bearish gap.
- Overlap: bottom = max(105, 103) = **105**, top = min(110, 106) = **106**. The BPR is **105 to 106**, midpoint 105.5, and exists at the close of candle 6.

The bullish-first case is the mirror image.

## Not included

Entries, stops, targets and filtering by higher-timeframe context.
