# 范例页库：`abacus`（算盘）

- **风格 DNA**：[`references/styles/abacus.md`](../../styles/abacus.md) ｜ **预设**：[`references/style-presets/abacus.json`](../../style-presets/abacus.json)
- **虚拟连贯题材**：《一颗一颗，算得清楚：小店上个月省下 12,870 元》（店铺与数字均为虚构）。
- **核心设计示范**：从拨出一个数到清零重来，一颗就是一份钱。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 拨出 12870 的算盘 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 算盘的一角 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四串珠子，电费最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 22 颗在左，8 颗在右 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 没拨的和拨好的 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 两颗在杆上，一颗在外 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一步多拨一颗 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 清了零的算盘 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 每一档拨几颗由 `abacus_shapes` 按数算出。
