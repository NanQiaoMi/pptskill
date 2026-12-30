# 范例页库：`longshadow`（长影）

- **风格 DNA**：[`references/styles/longshadow.md`](../../styles/longshadow.md) ｜ **预设**：[`references/style-presets/longshadow.json`](../../style-presets/longshadow.json)
- **虚拟连贯题材**：《小东西的长影子》（金额、页数与周数均为虚构或直接算出）。
- **核心设计示范**：小物件是现在，影子是它将来的样子或背后的分量。每页只有一个太阳；薄荷绿只写将来或重点，一页一处；数据页的影子长度就是数值。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 小苗投出大树，标题住在树冠里 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 低太阳，影子横过全页 | 中 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 影子是楼，一层是一年 | 满 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 数字印在影子最宽处 | 满 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同样的物件，不同的影子 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一个影子一句话 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一条贴地长影当时间轴 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 影子指向行动 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error；`shadow_shapes.py sun` 八页都是同一个光向。
