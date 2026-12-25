[English](README.md) | [中文](README.zh-CN.md) | 日本語 | [Русский](README.ru.md)

# ICT ビルディングブロック

ICT（Inner Circle Trader）が広めた価格アクションの「ビルディングブロック」の定義と検出コード。

各ブロックには次がある。

- [`definitions/ja/`](definitions/ja/) の定義ページ。同値、時間の空き、端のケースの扱いまで含めて、コードと突き合わせられる検出規則を書く。
- [`ict_blocks/`](ict_blocks/) の検出器。OHLC ローソクの列からそのブロックを見つける。使う情報は、パターンが完成した時点で既に分かっているものだけである（先読みしない）。

ICT の説明は記述的である。正確な数値と同値の規則は、このライブラリが選んだパラメータである。そうした既定値は、すべて変更できる関数引数になっている。

このライブラリが行うのはパターンの識別だけである。売買戦略、エントリー、エグジット、損切り、目標、バックテストは含まない。

## ビルディングブロック

| ブロック | 定義 | コード |
|---|---|---|
| スイング高値 / スイング安値 | [swing-points](definitions/ja/swing-points.md) | `ict_blocks/swing_points.py` |
| ボリュームインバランス（VI） | [volume-imbalance](definitions/ja/volume-imbalance.md) | `ict_blocks/volume_imbalance.py` |
| フェアバリューギャップ（FVG） | [fair-value-gap](definitions/ja/fair-value-gap.md) | `ict_blocks/fair_value_gap.py` |
| インバージョン FVG（IFVG） | [inversion-fair-value-gap](definitions/ja/inversion-fair-value-gap.md) | `ict_blocks/inversion_fair_value_gap.py` |
| バランスド・プライスレンジ（BPR） | [balanced-price-range](definitions/ja/balanced-price-range.md) | `ict_blocks/balanced_price_range.py` |
| オーダーブロック、2016 年版 | [order-block-2016](definitions/ja/order-block-2016.md) | `ict_blocks/order_block_2016.py` |
| オーダーブロック、2022 年版 | [order-block-2022](definitions/ja/order-block-2022.md) | `ict_blocks/order_block_2022.py` |
| オーダーブロック、2016 と 2022 の合成 | [order-block-combined](definitions/ja/order-block-combined.md) | `ict_blocks/order_block_combined.py` |
| ブレーカーブロック | [breaker-block](definitions/ja/breaker-block.md) | `ict_blocks/breaker.py` |
| 一般化ブレーカー | [generalized-breaker](definitions/ja/generalized-breaker.md) | `ict_blocks/generalized_breaker.py`, `ict_blocks/generalized_breaker_chain_confirm.py` |
| 一般化フェイラー・スイング | [generalized-failure-swing](definitions/ja/generalized-failure-swing.md) | `ict_blocks/generalized_failure_swing.py` |
| 上位時間足の水準でのフェイラー・スイング | [failure-swing-htf](definitions/ja/failure-swing-htf.md) | `ict_blocks/failure_swing_htf.py` |
| サスペンションブロック（SB） | [suspension-block](definitions/ja/suspension-block.md) | `ict_blocks/suspension_block.py` |
| 流動性の水準とスイープ | [liquidity](definitions/ja/liquidity.md) | `ict_blocks/liquidity.py` |
| 同値高値と同値安値 | [equal-highs-lows](definitions/ja/equal-highs-lows.md) | `ict_blocks/equal_highs_lows.py` |
| トレンドライン流動性 | [trendline-liquidity](definitions/ja/trendline-liquidity.md) | `ict_blocks/trendline_liquidity.py` |
| マーケットストラクチャーシフト（MSS） | [market-structure-shift](definitions/ja/market-structure-shift.md) | `ict_blocks/market_structure_shift.py` |
| デリバリー状態の変化（CISD） | [change-in-state-of-delivery](definitions/ja/change-in-state-of-delivery.md) | `ict_blocks/change_in_state_of_delivery.py` |
| プレミアムとディスカウント | [premium-discount](definitions/ja/premium-discount.md) | `ict_blocks/premium_discount.py` |
| 流動性へのドロー（DOL） | [draw-on-liquidity](definitions/ja/draw-on-liquidity.md) | `ict_blocks/draw_on_liquidity.py` |
| SMT ダイバージェンス | [smt-divergence](definitions/ja/smt-divergence.md) | `ict_blocks/smt_cycle.py` |

## インタラクティブなエクスプローラ

[`docs/`](docs/) の静的ページ。GitHub Pages は `main` の `/docs` から配信する。

- [ランディングページ](https://itchaincorporated.github.io/ict-building-blocks/ja/)
- [NQ 4時間足のローソク解剖](https://itchaincorporated.github.io/ict-building-blocks/ja/nq-4h-candle-anatomy.html) — 9 本の 4 時間 ET 窓、2010–2026
- [NQ 1時間足のローソク解剖](https://itchaincorporated.github.io/ict-building-blocks/ja/nq-1h-candle-anatomy.html) — 30 分刻みの 45 本の 1 時間 ET 窓、2010–2026

どちらも NQ 期近の 1 分足を使い、終値の方向、高値と安値が付いた時刻、始値からの距離を示す。

## インストール

パッケージは依存のない素の Python（3.9 以降）である。

```bash
pip install .
```

インストールせず、チェックアウトしたまま使うこともできる。リポジトリのルートで Python を実行する。

## 使い方

ローソクはタプルまたは辞書である。ほとんどの検出器は `(time, open, high, low, close)` を取る。`time` はローソクの始値時刻で、Unix 秒（UTC）である。始値を含まないローソクを受け取るものもある。入力形式は各モジュールの docstring に書いてある。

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

`tick`（その銘柄の最小価格刻み）を渡すと、価格はティック格子の上で比較される。`step`（ローソク 1 本あたりの秒数）を渡すと、日中の時間ギャップ規則が適用される。

## テスト

テストが使うのは合成ローソクだけである。

```bash
python3 -m unittest discover -s tests -t .
```

## 免責

このプロジェクトは教育と研究のためだけにある。投資助言ではなく、売買の推奨でもなく、どのパターンも利益になると主張するものでもない。取引には損失のリスクがある。

ICT（Inner Circle Trader）は第三者の名称であり、ここで述べる概念を指すためにだけ使う。このプロジェクトは ICT と関係がなく、ICT による承認もない。

## ライセンス

[MIT + NO CLAUDE (MITNC-1.0)](LICENSE)
