# 范例页库：`metro`（线路图）

- **风格 DNA**：[`references/styles/metro.md`](../../styles/metro.md) ｜ **预设**：[`references/style-presets/metro.json`](../../style-presets/metro.json)
- **虚拟连贯题材**：《开一家店，换几次车》（办事天数、趟数与流程均为虚构）。
- **核心设计示范**：开一家店从 23 天缩到 4 天。红线是人走的路，蓝、绿、黄、紫各是一个部门，换乘就是交接，线长就是天数，全部为矢量。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一条主线，四次换乘 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 把一个换乘站放大到满屏 | 满 |
| 03 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 走回起点的环线 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一条线画成数字，一站一天 | 中 |
| 05 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 两条线同一把尺，虚线是省下的 | 中 |
| 06 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 来回的条数就是趟数 | 中 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 五条线并成一条 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 空心线是还没开通的路 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。
