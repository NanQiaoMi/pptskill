# 范例页库：`ribbon`（折带）

- **风格 DNA**：[`references/styles/ribbon.md`](../../styles/ribbon.md) ｜ **预设**：[`references/style-presets/ribbon.json`](../../style-presets/ribbon.json)
- **虚拟连贯题材**：《把一天折开》（时间分配均为虚构）。
- **核心设计示范**：一条带子从第一页折到最后一页。正面绿是正在过的时间，反面深绿是折过去的那一下，橙色只有一个意思：属于自己的那一段。01→02、07→08 左右接上，04→05 上下接上，其余断开。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 带子折成 24，字住在空当里 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 带子停住，字接着走 | 轻 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一条带子就是 24 小时 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 数字大到冲出页面，竖笔接到下一页 | 满 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 两条同样长的带子，一条折了一道 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 带子宽到占半页，字印在上面 | 满 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一道折一步，走出页面 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 接住上一页的橙色 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error；`ribbon_shapes.py seams` 全部通过。
