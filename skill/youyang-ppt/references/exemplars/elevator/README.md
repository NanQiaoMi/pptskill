# 范例页库：`elevator`（电梯）

- **风格 DNA**：[`references/styles/elevator.md`](../../styles/elevator.md) ｜ **预设**：[`references/style-presets/elevator.json`](../../style-presets/elevator.json)
- **虚拟连贯题材**：《到了三楼，还有三层：六个阶段，走完三个》（项目与数字均为虚构）。
- **核心设计示范**：从停在三楼到六楼走出来，指针停在几就是走到第几步。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 指针停在三楼的老电梯，猫坐在里面 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 楼层盘特写，指着三 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四部电梯，早上升得最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 二十四个按钮亮着九个 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 全亮的面板和只亮六的面板 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 敞开的电梯门 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一步开一扇门，猫在第三扇里 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 指针到六楼，猫走出来 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 指针、按钮和升多高由 `elevator_shapes` 按数画出。
