# 范例页库：`constructivist`（构成）

- **风格 DNA**：[`references/styles/constructivist.md`](../../styles/constructivist.md) ｜ **预设**：[`references/style-presets/constructivist.json`](../../style-presets/constructivist.json)
- **虚拟连贯题材**：《从中间，劈开它：九道审批，砍到三道》（项目与数字均为虚构）。
- **核心设计示范**：封面楔子刚打进来，结尾那一块彻底分成两半。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 红楔从左下打进两块斜放的黑块之间 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一大块黑的里有一道拐弯的红缝 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 斜坡上五根楔子，合同那根最深、是红的 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 九块方块里三块被红楔劈开 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边九条短条一节搭一节，右边三条长条并排 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 红楔扎进一个黑圆的圆心 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 同一块黑的，楔子一步比一步深，第三步裂开 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 一大块黑的被红楔从中间彻底劈成两半 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 斜度、楔子的深浅由 `constructivist_shapes` 算出。
