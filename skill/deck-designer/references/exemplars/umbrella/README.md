# 范例页库：`umbrella`（雨伞）

- **风格 DNA**：[`references/styles/umbrella.md`](../../styles/umbrella.md) ｜ **预设**：[`references/style-presets/umbrella.json`](../../style-presets/umbrella.json)
- **虚拟连贯题材**：《一人撑一把：雨季的门店客流》（门店、雨量与人数均为虚构）。
- **核心设计示范**：一把伞是一个人，水面多高就是下了多少雨，全套只跟着一把黄伞走。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一条街的伞，一把黄的 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一把占半页的黄伞 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 水面多高就是下了多少 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一把是一个人，淡的是专门来的 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 干路五个人，湿路九把伞 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 浅路面上一把黄伞 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 伞、茶、伞桶，站成一排 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 水洼里映着天 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 把数、伞面和水面都由 `umbrella_shapes` 按数算出。
