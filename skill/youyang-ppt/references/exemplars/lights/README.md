# 范例页库：`lights`（红绿灯）

- **风格 DNA**：[`references/styles/lights.md`](../../styles/lights.md) ｜ **预设**：[`references/style-presets/lights.json`](../../style-presets/lights.json)
- **虚拟连贯题材**：《绿灯的，先走一步：四个项目怎么排》（公司与数字均为虚构）。
- **核心设计示范**：从第一辆开过去到第二辆准备起步，一直在同一个路口。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 路口亮着绿灯，蓝车开过去，三辆车排队 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 放大的红绿灯亮着红灯 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四个高低不同的灯箱，第四周最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 二十四盏灯里 15 盏是绿的 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边红灯前三辆车，右边绿灯过一辆 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 只有红灯亮着的红绿灯 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四组灯依次是绿、绿、黄、红 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 黄灯亮着，一辆橙色的车等着 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 灯箱的高由 `lights_shapes` 按数算出，一组灯只亮一盏。
