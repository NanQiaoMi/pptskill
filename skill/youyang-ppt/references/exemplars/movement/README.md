# 范例页库：`movement`（机芯）

- **风格 DNA**：[`references/styles/movement.md`](../../styles/movement.md) ｜ **预设**：[`references/style-presets/movement.json`](../../style-presets/movement.json)
- **虚拟连贯题材**：《一齿不差：一副眼镜的配制线》（工时、圈数与副数均为虚构）。
- **核心设计示范**：齿数就是数，挨着的两只轮真的咬得上，快几倍由齿数算出来。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一枚完整的机芯，从右边出血 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一只放大到出血的摆轮 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一个齿是一分钟 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一颗螺丝是一副 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一只大轮，带两只小轮 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 只有一个空孔和一颗螺丝 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 转一圈，带动二百四十圈 | 满 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 翻到正面，看见时间 | 中 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 齿数、轴距与相位由 `movement_shapes` 计算。
