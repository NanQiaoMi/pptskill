# 范例页库：`bookshelf`（书架）

- **风格 DNA**：[`references/styles/bookshelf.md`](../../styles/bookshelf.md) ｜ **预设**：[`references/style-presets/bookshelf.json`](../../style-presets/bookshelf.json)
- **虚拟连贯题材**：《读到哪里了：一个读书会的一年》（读书会、人数与本数均为虚构）。
- **核心设计示范**：一本是一本，书多高就是读了多少，包着的就是还没读。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 满架的书，一面空墙 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一摞搬下来的书 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 书多高就是读了几本 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一本是一本，没拆的包着 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 一样厚的书，两本和五本 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一本翻开的书 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一本书的四个样子 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 空着的一格，一盏灯 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 本数、高度和厚度都由 `bookshelf_shapes` 按数算出。
