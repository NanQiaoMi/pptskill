# 范例页库：`treering`（年轮）

- **风格 DNA**：[`references/styles/treering.md`](../../styles/treering.md) ｜ **预设**：[`references/style-presets/treering.json`](../../style-presets/treering.json)
- **虚拟连贯题材**：《一年一圈，都记着：一家面包房八年开了 44 家店》（店和数字均为虚构）。
- **核心设计示范**：封面一截老树；结尾还是木桩，上面发出一棵新苗。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一截老树的横切面，第十五圈是珊瑚色 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 四根树干从上到下 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 半截木头八圈，最外一圈最宽 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 四十四截圆木，后 3 截是空印子 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边外圈很窄，右边外圈很宽的两截木头 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 放大的一截木头，中间几圈很窄 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四截木头一截比一截大，第四截只有印子 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 木桩上发出一棵小苗 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 数据页的圈宽是家数，每家一道细线。
