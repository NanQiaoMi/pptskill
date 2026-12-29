# 范例页库：`pointillist`（点彩）

- **风格 DNA**：[`references/styles/pointillist.md`](../../styles/pointillist.md) ｜ **预设**：[`references/style-presets/pointillist.json`](../../style-presets/pointillist.json)
- **虚拟连贯题材**：《退一步，就看见海：一家小店五年攒下的客人》（项目与数字均为虚构）。
- **核心设计示范**：封面是落日的海，结尾是傍晚的海，船从左边开到了右边。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 用色点拼出来的海、落日和一条红帆船 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 放大的彩色圆点 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五棵用点拼的树，老客介绍那棵最大、是红的 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 三百六十五个点排成一轮太阳，最外圈是淡的 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边几个大圆点，右边一棵点出来的树 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一条用点堆出来、越往右越高的坡 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四幅圆画，点越来越多，第三幅成形 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 傍晚的海，月亮和红帆船 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 每个点的位置由 `pointillist_shapes` 算出，树冠上的点数严格等于数字。
