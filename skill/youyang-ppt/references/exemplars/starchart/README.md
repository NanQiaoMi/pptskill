# 范例页库：`starchart`（星图）

- **风格 DNA**：[`references/styles/starchart.md`](../../styles/starchart.md) ｜ **预设**：[`references/style-presets/starchart.json`](../../style-presets/starchart.json)
- **虚拟连贯题材**：《十一位客人》（店铺、人物与数字均为虚构）。
- **核心设计示范**：一颗星是一个，线是关系；深夜蓝上只有一处橙色。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 十一颗星连成一栋屋子 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 四十道雨，一道是橙色的 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一颗星是一位客人 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 月亮亮着的面积就是比例 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同样大的两张盘，一颗和十一颗 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 星轨在转，窗户不动 | 满 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 从月牙到满月 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 顺着北斗找到那盏灯 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 `sky_shapes.py count` 数过星星。
