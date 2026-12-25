English | [中文](README.zh-CN.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

# ICT Building Blocks

Definitions and detector code for the price-action "building blocks" popularized by ICT (Inner Circle Trader).

Each building block has:

- a definition page in [`definitions/`](definitions/) with exact, code-checkable detection rules, including how ties, time gaps and edge cases are handled; and
- a detector in [`ict_blocks/`](ict_blocks/) that finds it in a sequence of OHLC candles, using only information available when the pattern completes (no lookahead).

Where ICT's teaching is descriptive, the exact numbers and tie rules are parameter choices of this library. Every such default is a function argument you can change.

This library only identifies patterns. It contains no trading strategy, entries, exits, stops, targets or backtests.

## Building blocks

| Building block | Definition | Code |
|---|---|---|
| Swing high / swing low | [swing-points](definitions/swing-points.md) | `ict_blocks/swing_points.py` |
| Volume imbalance | [volume-imbalance](definitions/volume-imbalance.md) | `ict_blocks/volume_imbalance.py` |
| Fair value gap (FVG) | [fair-value-gap](definitions/fair-value-gap.md) | `ict_blocks/fair_value_gap.py` |
| Inversion fair value gap (IFVG) | [inversion-fair-value-gap](definitions/inversion-fair-value-gap.md) | `ict_blocks/inversion_fair_value_gap.py` |
| Balanced price range (BPR) | [balanced-price-range](definitions/balanced-price-range.md) | `ict_blocks/balanced_price_range.py` |
| Order block, 2016 variant | [order-block-2016](definitions/order-block-2016.md) | `ict_blocks/order_block_2016.py` |
| Order block, 2022 variant | [order-block-2022](definitions/order-block-2022.md) | `ict_blocks/order_block_2022.py` |
| Order block, combined 2016 + 2022 | [order-block-combined](definitions/order-block-combined.md) | `ict_blocks/order_block_combined.py` |
| Breaker block | [breaker-block](definitions/breaker-block.md) | `ict_blocks/breaker.py` |
| Generalized breaker | [generalized-breaker](definitions/generalized-breaker.md) | `ict_blocks/generalized_breaker.py`, `ict_blocks/generalized_breaker_chain_confirm.py` |
| Generalized failure swing | [generalized-failure-swing](definitions/generalized-failure-swing.md) | `ict_blocks/generalized_failure_swing.py` |
| Failure swing at a higher-timeframe level | [failure-swing-htf](definitions/failure-swing-htf.md) | `ict_blocks/failure_swing_htf.py` |
| Suspension block | [suspension-block](definitions/suspension-block.md) | `ict_blocks/suspension_block.py` |
| Liquidity levels and sweeps | [liquidity](definitions/liquidity.md) | `ict_blocks/liquidity.py` |
| Equal highs and lows | [equal-highs-lows](definitions/equal-highs-lows.md) | `ict_blocks/equal_highs_lows.py` |
| Trendline liquidity | [trendline-liquidity](definitions/trendline-liquidity.md) | `ict_blocks/trendline_liquidity.py` |
| Market structure shift (MSS) | [market-structure-shift](definitions/market-structure-shift.md) | `ict_blocks/market_structure_shift.py` |
| Change in state of delivery (CISD) | [change-in-state-of-delivery](definitions/change-in-state-of-delivery.md) | `ict_blocks/change_in_state_of_delivery.py` |
| Premium and discount | [premium-discount](definitions/premium-discount.md) | `ict_blocks/premium_discount.py` |
| Draw on liquidity | [draw-on-liquidity](definitions/draw-on-liquidity.md) | `ict_blocks/draw_on_liquidity.py` |
| SMT divergence | [smt-divergence](definitions/smt-divergence.md) | `ict_blocks/smt_cycle.py` |

## Interactive explorers

Static pages in [`docs/`](docs/), for GitHub Pages from `main` / `/docs`:

- [Landing page](https://itchaincorporated.github.io/ict-building-blocks/)
- [NQ 4-hour candle anatomy](https://itchaincorporated.github.io/ict-building-blocks/nq-4h-candle-anatomy.html) — nine 4-hour ET windows, 2010–2026
- [NQ 1-hour candle anatomy](https://itchaincorporated.github.io/ict-building-blocks/nq-1h-candle-anatomy.html) — 45 one-hour ET windows on a 30-minute grid, 2010–2026

Both use NQ front-month 1-minute bars and show close direction, the time of the high and the low, and distance from the open.

## Install

The package is plain Python (3.9 or newer) with no dependencies.

```bash
pip install .
```

Or use it from a checkout without installing: run Python from the repository root.

## Use

Candles are tuples or dicts. Most detectors take `(time, open, high, low, close)`, where `time` is the candle's open time in Unix seconds (UTC). Some accept candles without the open. The input format is described in each module's docstring.

```python
from ict_blocks.fair_value_gap import fair_value_gaps
from ict_blocks.swing_points import swing_highs, swing_lows

candles = [
    # time, open, high, low, close
    (0,   100, 104,  99, 103),
    (60,  105, 113, 104.5, 112),
    (120, 114, 119, 109, 118),
]

for gap in fair_value_gaps(candles, tick=0.25, step=60):
    print(gap["kind"], gap["bottom"], gap["top"])
```

Pass `tick` (the instrument's minimum price increment) so prices are compared on the tick grid, and `step` (seconds per candle) so the intraday time-gap rules apply.

## Tests

The tests use synthetic candles only.

```bash
python3 -m unittest discover -s tests -t .
```

## Disclaimer

This project is for education and research only. It is not financial advice, not a trading recommendation, and not a claim that any pattern is profitable. Trading involves risk of loss.

ICT (Inner Circle Trader) is a third-party name used only to identify the concepts described here. This project is not affiliated with or endorsed by ICT.

## License

[MIT + NO CLAUDE (MITNC-1.0)](LICENSE)
