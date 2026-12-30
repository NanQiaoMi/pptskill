# 范例页库：`cake`（蛋糕）

- **风格 DNA**：[`references/styles/cake.md`](../../styles/cake.md) ｜ **预设**：[`references/style-presets/cake.json`](../../style-presets/cake.json)
- **虚拟连贯题材**：《切一块给你：一家甜品店怎么给店员分成》（店名、金额与年数均为虚构）。
- **核心设计示范**：切下几成就是几成，一根蜡烛是一年，同样大的蛋糕才能比。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一刀切开，看得见夹层 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一颗草莓占半页 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 切多大就是占多少 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一根蜡烛是一年 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同样大，切掉的不一样 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一只吃空的盘子 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 同一个蛋糕，四步做完 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 天黑了，剩最后一块 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 份额、高度和个数都由 `cake_shapes` 按数算出。
