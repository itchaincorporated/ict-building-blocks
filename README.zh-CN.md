[English](README.md) | 中文 | [日本語](README.ja.md) | [Русский](README.ru.md)

# ICT 构件

ICT（Inner Circle Trader）所推广的价格行为「构件」的定义与检测代码。

每个构件都有：

- [`definitions/zh-CN/`](definitions/zh-CN/) 中的一页定义，写出可与代码逐条核对的检测规则，包括价格相等、时间缺口和边界情形如何处理；
- [`ict_blocks/`](ict_blocks/) 中的一个检测器，在一段 OHLC K 线序列里找出该构件，并且只用形态完成时已经能够得到的信息（不使用未来数据）。

ICT 的讲授偏描述。凡是精确数字与平局规则，都是本库的参数选择。每一项默认值都是你可以改动的函数参数。

本库只识别形态。它不包含交易策略、进场、出场、止损、目标或回测。

## 构件

| 构件 | 定义 | 代码 |
|---|---|---|
| 摆动高点 / 摆动低点 | [swing-points](definitions/zh-CN/swing-points.md) | `ict_blocks/swing_points.py` |
| 成交量失衡（VI） | [volume-imbalance](definitions/zh-CN/volume-imbalance.md) | `ict_blocks/volume_imbalance.py` |
| 公允价值缺口（FVG） | [fair-value-gap](definitions/zh-CN/fair-value-gap.md) | `ict_blocks/fair_value_gap.py` |
| 反转公允价值缺口（IFVG） | [inversion-fair-value-gap](definitions/zh-CN/inversion-fair-value-gap.md) | `ict_blocks/inversion_fair_value_gap.py` |
| 平衡价格区间（BPR） | [balanced-price-range](definitions/zh-CN/balanced-price-range.md) | `ict_blocks/balanced_price_range.py` |
| 订单块，2016 变体 | [order-block-2016](definitions/zh-CN/order-block-2016.md) | `ict_blocks/order_block_2016.py` |
| 订单块，2022 变体 | [order-block-2022](definitions/zh-CN/order-block-2022.md) | `ict_blocks/order_block_2022.py` |
| 订单块，2016 与 2022 合并 | [order-block-combined](definitions/zh-CN/order-block-combined.md) | `ict_blocks/order_block_combined.py` |
| 破坏块（breaker） | [breaker-block](definitions/zh-CN/breaker-block.md) | `ict_blocks/breaker.py` |
| 广义破坏块 | [generalized-breaker](definitions/zh-CN/generalized-breaker.md) | `ict_blocks/generalized_breaker.py`, `ict_blocks/generalized_breaker_chain_confirm.py` |
| 广义失败摆动 | [generalized-failure-swing](definitions/zh-CN/generalized-failure-swing.md) | `ict_blocks/generalized_failure_swing.py` |
| 更高时间框架水平上的失败摆动 | [failure-swing-htf](definitions/zh-CN/failure-swing-htf.md) | `ict_blocks/failure_swing_htf.py` |
| 悬停块（SB） | [suspension-block](definitions/zh-CN/suspension-block.md) | `ict_blocks/suspension_block.py` |
| 流动性水平与扫荡 | [liquidity](definitions/zh-CN/liquidity.md) | `ict_blocks/liquidity.py` |
| 等高点与等低点 | [equal-highs-lows](definitions/zh-CN/equal-highs-lows.md) | `ict_blocks/equal_highs_lows.py` |
| 趋势线流动性 | [trendline-liquidity](definitions/zh-CN/trendline-liquidity.md) | `ict_blocks/trendline_liquidity.py` |
| 市场结构转换（MSS） | [market-structure-shift](definitions/zh-CN/market-structure-shift.md) | `ict_blocks/market_structure_shift.py` |
| 交付状态变化（CISD） | [change-in-state-of-delivery](definitions/zh-CN/change-in-state-of-delivery.md) | `ict_blocks/change_in_state_of_delivery.py` |
| 溢价与折价 | [premium-discount](definitions/zh-CN/premium-discount.md) | `ict_blocks/premium_discount.py` |
| 流动性吸引（DOL） | [draw-on-liquidity](definitions/zh-CN/draw-on-liquidity.md) | `ict_blocks/draw_on_liquidity.py` |
| SMT 背离 | [smt-divergence](definitions/zh-CN/smt-divergence.md) | `ict_blocks/smt_cycle.py` |

## 交互式浏览器

[`docs/`](docs/) 中的静态页面，供 GitHub Pages 从 `main` 的 `/docs` 发布：

- [首页](https://itchaincorporated.github.io/ict-building-blocks/zh-CN/)
- [NQ 4 小时 K 线解剖](https://itchaincorporated.github.io/ict-building-blocks/zh-CN/nq-4h-candle-anatomy.html) — 九个 4 小时 ET 窗口，2010–2026
- [NQ 1 小时 K 线解剖](https://itchaincorporated.github.io/ict-building-blocks/zh-CN/nq-1h-candle-anatomy.html) — 30 分钟网格上的 45 个 1 小时 ET 窗口，2010–2026

两者都使用 NQ 近月 1 分钟 K 线，展示收盘方向、最高价与最低价出现的时间，以及价格离开开盘价的距离。

## 安装

该包是纯 Python（3.9 或更新），没有依赖。

```bash
pip install .
```

也可以不安装，直接从检出的仓库使用：在仓库根目录运行 Python。

## 使用

K 线是元组或字典。大多数检测器接受 `(time, open, high, low, close)`，其中 `time` 是该 K 线开盘时间的 Unix 秒（UTC）。有些检测器接受不含开盘价的 K 线。输入格式写在每个模块的 docstring 里。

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

传入 `tick`（该品种的最小价格变动），价格就在 tick 网格上比较；传入 `step`（每根 K 线的秒数），日内的时间缺口规则才会生效。

## 测试

测试只使用合成 K 线。

```bash
python3 -m unittest discover -s tests -t .
```

## 免责声明

本项目仅供教育与研究。它不是财务建议，不是交易建议，也不声称任何形态能够盈利。交易有亏损风险。

ICT（Inner Circle Trader）是第三方名称，仅用于标识此处描述的概念。本项目与 ICT 无隶属关系，亦未获其背书。

## 许可证

[MIT + NO CLAUDE (MITNC-1.0)](LICENSE)
