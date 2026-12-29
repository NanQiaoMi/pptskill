# 范例页库：`parachute`（降落伞）

- **风格 DNA**：[`references/styles/parachute.md`](../../styles/parachute.md) ｜ **预设**：[`references/style-presets/parachute.json`](../../style-presets/parachute.json)
- **虚拟连贯题材**：《慢慢降，稳稳落：一次分四批的上线》（项目与数字均为虚构）。
- **核心设计示范**：封面还在半空，结尾正好落在靶心上，一直是同一顶伞。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 珊瑚粉底上，一顶蓝黄白的降落伞挂着木箱，正对着地上的靶心 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 放大的降落伞伞面 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四摞箱子，第四批最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 三十六顶降落伞里 35 顶有颜色 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边箱子歪着砸进地里，右边挂着伞落在靶心上 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一顶小降落伞，底下远处一个靶心 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 降落伞一步步往下，第三步有颜色，最后一步是靶心 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 降落伞带着箱子落在靶心上 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 箱子的高矮和落点由 `parachute_shapes` 算出。
