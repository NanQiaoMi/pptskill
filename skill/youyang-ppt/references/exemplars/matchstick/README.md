# 范例页库：`matchstick`（火柴）

- **风格 DNA**：[`references/styles/matchstick.md`](../../styles/matchstick.md) ｜ **预设**：[`references/style-presets/matchstick.json`](../../style-presets/matchstick.json)
- **虚拟连贯题材**：《擦一下：一个点子怎么着起来》（店名、人名与数字均为虚构）。
- **核心设计示范**：烧掉多长就是用了多少，一根火柴是一次，火苗多高数就多大。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 盒子里少了一根，它正亮着 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 放大到只剩火柴头 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 烧掉多长就是花了多少 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一匣二十根，第十七根才着 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 一根的火和一捆的火 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 黑里只有一点亮 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 前一根点着后一根 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 天亮了，火柴搭成小屋 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 长度、高度和根数都由 `match_shapes` 按数算出。
