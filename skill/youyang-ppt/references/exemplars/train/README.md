# 范例页库：`train`（小火车）

- **风格 DNA**：[`references/styles/train.md`](../../styles/train.md) ｜ **预设**：[`references/style-presets/train.json`](../../style-presets/train.json)
- **虚拟连贯题材**：《再挂一节，就能开车：五个模块，已经接好四个》（项目与数字均为虚构）。
- **核心设计示范**：从还差一节到五节一起开走，挂上几节就是接好几个。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 四节挂好、一节没挂的小火车 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 车头和连杆的特写 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四节平板车，数据那节最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 四十节里 28 节装了货 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 分开的三节和挂成一列的三节 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 两节隔开的车厢 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一步多挂一节 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 往右开的火车 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 车头、车厢和货箱由 `train_shapes` 画出，货箱高度按数算。
