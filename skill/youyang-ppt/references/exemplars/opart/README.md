# 范例页库：`opart`（视幻）

- **风格 DNA**：[`references/styles/opart.md`](../../styles/opart.md) ｜ **预设**：[`references/style-presets/opart.json`](../../style-presets/opart.json)
- **虚拟连贯题材**：《盯住一格，它就变大：全年只押一个产品》（项目与数字均为虚构）。
- **核心设计示范**：封面白底，一格鼓起来；结尾翻成黑底，还是那一格，一直只有一处蓝。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 黑白格子铺满一页，正中一格鼓成蓝色的球，标题写在里面 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 往里收的黑白格子隧道，一格是蓝的 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 条纹里鼓起五颗球，短视频那颗最大、是蓝的 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 三十六个圆点里只有一个是大的蓝圆 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边每格一样大的棋盘，右边中间一格鼓起来 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 起伏的黑白竖条，其中一条是蓝的 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 条纹里的球一步比一步大，第三颗是蓝的 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 黑底反白的格子，中间一格蓝 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 球的面积和格子的疏密由 `opart_shapes` 算出。
