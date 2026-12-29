# 范例页库：`lightroom`（光室）

- **风格 DNA**：[`references/styles/lightroom.md`](../../styles/lightroom.md) ｜ **预设**：[`references/style-presets/lightroom.json`](../../style-presets/lightroom.json)
- **虚拟连贯题材**：《只做一件事：一家小店的明年计划》（项目与数字均为虚构）。
- **核心设计示范**：封面人站得很远，窗在墙上；结尾凑到窗前，窗占了半页。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一间桃色的空屋，墙上一扇方窗，窗前一个小小的背影 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 暗屋里一条竖着的光缝，光斜着铺到地上 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五面墙上的窗一扇比一扇大，墙也越来越亮 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一栋楼三十扇窗，九扇亮着 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边五扇小窗的暗屋，右边一扇大窗的亮屋 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一扇圆窗下，一个人站在地上的光圈里 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 同一扇窗的帘子一步步拉高，第三步全开 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 一大一小两个背影站在一扇大窗前 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 色阶、窗的大小和人影由 `lightroom_shapes` 算出。
