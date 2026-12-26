# 范例页库：`caisson`（藻井）

- **风格 DNA**：[`references/styles/caisson.md`](../../styles/caisson.md) ｜ **预设**：[`references/style-presets/caisson.json`](../../style-presets/caisson.json)
- **虚拟连贯题材**：《一层层，往里收：一家书店把一年讲到一个点上》（件数、周数与百分比均为虚构）。
- **核心设计示范**：一层套一层往里收，里面的方是外面的一半大，正中那朵花就是结论。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 抬头看见整口井 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一朵花放大到出血 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 收一次砍一半 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一格一周，真有十八朵 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 十二朵对一朵 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 几道线，一朵花 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 同一朵花走四步 | 轻 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 只剩十二瓣 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 方的大小由 `caisson_shapes.nested` 按数画出，面积与数一致。
