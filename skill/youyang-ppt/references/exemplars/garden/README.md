# 范例页库：`garden`（园林）

- **风格 DNA**：[`references/styles/garden.md`](../../styles/garden.md) ｜ **预设**：[`references/style-presets/garden.json`](../../style-presets/garden.json)
- **虚拟连贯题材**：《换个门进去：一座园子改了参观路线》（人数、分钟数与窗数均为虚构）。
- **核心设计示范**：门开多大数就多大，门套着门就是一步步走进去，字写在白墙上。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 从一道门看进园子 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一扇出血的海棠窗 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 门的面积就是人数 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一扇窗是一个 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 小门长队，大门短队 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 只有影子和一个人 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 门套着门，远近就是时间 | 满 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 夜里亮着的门 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 门的大小由 `garden_shapes` 按数或按透视算出。
