# 范例页库：`bamboo`（竹编）

- **风格 DNA**：[`references/styles/bamboo.md`](../../styles/bamboo.md) ｜ **预设**：[`references/style-presets/bamboo.json`](../../style-presets/bamboo.json)
- **虚拟连贯题材**：《一人一根篾：两百个邻居修好一座桥》（人数、户数、天数与板数均为虚构）。
- **核心设计示范**：一根篾是一个，一圈是一个；青的是新编的，黄的是编好的。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 提梁当桥，篮子编到一半 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 出血的斜纹特写 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 匾边一个篾头是一个人 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一个六角孔是一户 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 一根只断一处，换新的是青篾 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 只有一根篾 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一圈是一天，篮子一步步长高 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 篮子收口装满，桥上走满人 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 编法的上下关系由 `basket_shapes.over` 决定，根数、圈数、孔数由函数按数画。
