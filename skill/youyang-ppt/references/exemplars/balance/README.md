# 范例页库：`balance`（悬挂）

- **风格 DNA**：[`references/styles/balance.md`](../../styles/balance.md) ｜ **预设**：[`references/style-presets/balance.json`](../../style-presets/balance.json)
- **虚拟连贯题材**：《小的那头，也有分量》（虚构的琴行客户账本，数字均为虚构）。
- **核心设计示范**：每页换一种挂法；杆只有平、斜、断三种状态，支点和角度都是算出来的。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 大的靠近支点，小的在最远处 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一块挂着的牌子 | 轻 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 能读数的杆秤 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一家把杆压弯 | 满 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 一根绳和三根绳 | 满 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 断了一根，杆翻过去 | 中 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一步比一步平 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 两层杆，一大三小 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。`hang_shapes.py moments` 量过平着的杆两边力矩相等。
