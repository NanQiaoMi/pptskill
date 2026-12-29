# 范例页库：`papercut`（剪纸拼贴）

- **风格 DNA**：[`references/styles/papercut.md`](../../styles/papercut.md) ｜ **预设**：[`references/style-presets/papercut.json`](../../style-presets/papercut.json)
- **虚拟连贯题材**：《上学路上，缺一片树荫》（学校、路线与数据均为虚构）。
- **核心设计示范**：同一棵树从头用到尾，封面缺一块，结尾补上。五种颜色，全部为矢量。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 缺口就是主题 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一片叶子放到最大 | 满 |
| 03 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 树是剪掉的洞 | 满 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 高度差就是数字 | 中 |
| 05 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 图表就是那条路 | 中 |
| 06 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 人数数得出来 | 满 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 最后一张换色 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 三件事补上缺口 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。
