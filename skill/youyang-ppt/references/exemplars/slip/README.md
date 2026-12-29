# 范例页库：`slip`（错位）

- **风格 DNA**：[`references/styles/slip.md`](../../styles/slip.md) ｜ **预设**：[`references/style-presets/slip.json`](../../style-presets/slip.json)
- **虚拟连贯题材**：《说好周五到》（虚构的定做家具店，数字均为虚构）。
- **核心设计示范**：同一把椅子，第 2 页错开，最后一页合上；橙红只给错得最远的那一条。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 钟，只推开一条 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 椅子，只切一刀 | 轻 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 货车，离竖线多远就是几天 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 切成 25 条的 96 | 满 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一张脸，散开和合上 | 满 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一个字，层层推歪 | 满 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一条比一条靠近 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 椅子合上了 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。`slip_shapes.py measure` 量过推开的距离。
