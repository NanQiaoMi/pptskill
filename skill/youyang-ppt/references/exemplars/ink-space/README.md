# 范例页库：`ink-space`（东方留白）

- **风格 DNA**：[`references/styles/ink-space.md`](../../styles/ink-space.md) ｜ **预设**：[`references/style-presets/ink-space.json`](../../style-presets/ink-space.json)
- **虚拟连贯题材**：《等一张纸：青溪竹纸的七十二道手》，与 `editorial-magazine` 同一座虚构小镇（人物与数据均为虚构）。一百天里砍竹 4、沤竹 60、蒸煮 9、抄纸 16、晒纸 11。
- **核心设计示范**：一页一个墨画的物象，标题竖排在右侧，浓墨是重点、淡墨是其余，朱印全套只在封面盖一次。全部为矢量，没有配图。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 竹竿穿进白纸，逐节变淡 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一条水线分开实体和倒影 | 满 |
| 03 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 白纸盖住浓墨，墨仍透出来 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一浓一淡两笔，长度就是占比 | 中 |
| 05 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 重点用浓墨，不用朱红 | 轻 |
| 06 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 差别画在两张纸里面 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 墨点面积等于天数 | 轻 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 白纸上落下第一笔，呼应封面 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。
