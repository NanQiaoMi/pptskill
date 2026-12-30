# 范例页库：`cutaway`（剖面楼）

- **风格 DNA**：[`references/styles/cutaway.md`](../../styles/cutaway.md) ｜ **预设**：[`references/style-presets/cutaway.json`](../../style-presets/cutaway.json)
- **虚拟连贯题材**：《一栋老楼的用电账本》（楼、住户与数字均为虚构）。
- **核心设计示范**：一间房是一件事，面积就是占比，亮灯的是重点；夜里讲情绪，白天讲步骤。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 四层十二间，各过各的 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一条扶手带到亮着的门 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 房间面积就是占比 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 整页只有冰箱亮着 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一栋楼，只有灯不一样 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 没有人的亮屋子 | 满 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四间房走完四步 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 天亮了，大家坐到一起 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 `house_shapes.py rooms` 量过面积和亮灯数。
