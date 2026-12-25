[English](README.md) | [中文](README.zh-CN.md) | [日本語](README.ja.md) | Русский

# Строительные блоки ICT

Определения и код детекторов для ценовых «строительных блоков», которые популяризировал ICT (Inner Circle Trader).

У каждого блока есть:

- страница определения в [`definitions/ru/`](definitions/ru/) с правилами обнаружения, которые можно сверить с кодом, включая равенство цен, разрывы по времени и краевые случаи;
- детектор в [`ict_blocks/`](ict_blocks/), который находит блок в последовательности свечей OHLC и использует только ту информацию, которая уже известна в момент завершения фигуры (без заглядывания в будущее).

Там, где изложение ICT остаётся описательным, точные числа и правила равенства — это выбор параметров данной библиотеки. Каждое такое значение по умолчанию является аргументом функции, и его можно изменить.

Библиотека только опознаёт фигуры. В ней нет торговой стратегии, входов, выходов, стопов, целей и бэктестов.

## Строительные блоки

| Блок | Определение | Код |
|---|---|---|
| Свинговый хай / свинговый лоу | [swing-points](definitions/ru/swing-points.md) | `ict_blocks/swing_points.py` |
| Объёмный дисбаланс (VI) | [volume-imbalance](definitions/ru/volume-imbalance.md) | `ict_blocks/volume_imbalance.py` |
| Разрыв справедливой стоимости (FVG) | [fair-value-gap](definitions/ru/fair-value-gap.md) | `ict_blocks/fair_value_gap.py` |
| Инверсионный FVG (IFVG) | [inversion-fair-value-gap](definitions/ru/inversion-fair-value-gap.md) | `ict_blocks/inversion_fair_value_gap.py` |
| Сбалансированный ценовой диапазон (BPR) | [balanced-price-range](definitions/ru/balanced-price-range.md) | `ict_blocks/balanced_price_range.py` |
| Ордер-блок, вариант 2016 | [order-block-2016](definitions/ru/order-block-2016.md) | `ict_blocks/order_block_2016.py` |
| Ордер-блок, вариант 2022 | [order-block-2022](definitions/ru/order-block-2022.md) | `ict_blocks/order_block_2022.py` |
| Ордер-блок, совмещение 2016 и 2022 | [order-block-combined](definitions/ru/order-block-combined.md) | `ict_blocks/order_block_combined.py` |
| Брейкер-блок | [breaker-block](definitions/ru/breaker-block.md) | `ict_blocks/breaker.py` |
| Обобщённый брейкер | [generalized-breaker](definitions/ru/generalized-breaker.md) | `ict_blocks/generalized_breaker.py`, `ict_blocks/generalized_breaker_chain_confirm.py` |
| Обобщённый фейлер-свинг | [generalized-failure-swing](definitions/ru/generalized-failure-swing.md) | `ict_blocks/generalized_failure_swing.py` |
| Фейлер-свинг у уровня старшего таймфрейма | [failure-swing-htf](definitions/ru/failure-swing-htf.md) | `ict_blocks/failure_swing_htf.py` |
| Блок подвеса (SB) | [suspension-block](definitions/ru/suspension-block.md) | `ict_blocks/suspension_block.py` |
| Уровни ликвидности и свипы | [liquidity](definitions/ru/liquidity.md) | `ict_blocks/liquidity.py` |
| Равные хаи и лои | [equal-highs-lows](definitions/ru/equal-highs-lows.md) | `ict_blocks/equal_highs_lows.py` |
| Ликвидность трендовой линии | [trendline-liquidity](definitions/ru/trendline-liquidity.md) | `ict_blocks/trendline_liquidity.py` |
| Смена рыночной структуры (MSS) | [market-structure-shift](definitions/ru/market-structure-shift.md) | `ict_blocks/market_structure_shift.py` |
| Смена состояния поставки (CISD) | [change-in-state-of-delivery](definitions/ru/change-in-state-of-delivery.md) | `ict_blocks/change_in_state_of_delivery.py` |
| Премия и дисконт | [premium-discount](definitions/ru/premium-discount.md) | `ict_blocks/premium_discount.py` |
| Притяжение ликвидности (DOL) | [draw-on-liquidity](definitions/ru/draw-on-liquidity.md) | `ict_blocks/draw_on_liquidity.py` |
| Дивергенция SMT | [smt-divergence](definitions/ru/smt-divergence.md) | `ict_blocks/smt_cycle.py` |

## Интерактивные обозреватели

Статические страницы в [`docs/`](docs/) для GitHub Pages из `main` / `/docs`:

- [Начальная страница](https://itchaincorporated.github.io/ict-building-blocks/ru/)
- [Анатомия 4-часовых свечей NQ](https://itchaincorporated.github.io/ict-building-blocks/ru/nq-4h-candle-anatomy.html) — девять 4-часовых окон ET, 2010–2026
- [Анатомия часовых свечей NQ](https://itchaincorporated.github.io/ict-building-blocks/ru/nq-1h-candle-anatomy.html) — 45 часовых окон ET на сетке 30 минут, 2010–2026

Обе страницы берут минутные бары фронт-месяца NQ и показывают направление закрытия, время хая и лоя и расстояние от цены открытия.

## Установка

Пакет — обычный Python (3.9 или новее) без зависимостей.

```bash
pip install .
```

Можно пользоваться им из каталога без установки: запускайте Python из корня репозитория.

## Использование

Свечи — это кортежи или словари. Большинство детекторов принимают `(time, open, high, low, close)`, где `time` — время открытия свечи в секундах Unix (UTC). Некоторые принимают свечи без цены открытия. Формат входа описан в docstring каждого модуля.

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

Передайте `tick` (минимальный шаг цены инструмента), чтобы цены сравнивались на сетке тика, и `step` (секунд на свечу), чтобы применялись внутридневные правила разрыва по времени.

## Тесты

В тестах только синтетические свечи.

```bash
python3 -m unittest discover -s tests -t .
```

## Оговорка

Проект предназначен только для обучения и исследований. Это не финансовая рекомендация, не торговая рекомендация и не утверждение, что какая-либо фигура прибыльна. Торговля связана с риском убытка.

ICT (Inner Circle Trader) — стороннее имя, оно используется только чтобы обозначить описанные здесь понятия. Проект не связан с ICT и не одобрен ICT.

## Лицензия

[MIT + NO CLAUDE (MITNC-1.0)](LICENSE)
