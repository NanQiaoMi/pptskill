# 范例页库：`pool`（泳池）

- **风格 DNA**：[`references/styles/pool.md`](../../styles/pool.md) ｜ **预设**：[`references/style-presets/pool.json`](../../style-presets/pool.json)
- **虚拟连贯题材**：《游到对岸：一个午间游泳班的八个星期》（人名、米数与课数均为虚构）。
- **核心设计示范**：指尖停在几米数就是几，一个浮标是一个，池底多深数就多深。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 斜着俯视的一池水 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 贴着水面看一根泳道线 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 指尖的位置就是米数 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一个浮标是一节课 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一把尺量人和水深 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 池底往上看，只有一个人 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 剖开的池子，一步一个位置 | 满 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 天黑亮灯，人走了 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 位置、深浅和个数都由 `pool_shapes` 按数算出。
