# 范例页库：`snowball`（雪球）

- **风格 DNA**：[`references/styles/snowball.md`](../../styles/snowball.md) ｜ **预设**：[`references/style-presets/snowball.json`](../../style-presets/snowball.json)
- **虚拟连贯题材**：《推一把，越滚越大：回头客从 40 人到 640 人》（店铺与数字均为虚构）。
- **核心设计示范**：从推第一把到接着推，雪球一直在往前滚。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 企鹅推着大雪球下坡，坡顶有一个小雪球 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 企鹅低头看一个小雪球 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四个大小不同的雪球，城东店最大 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 二十四个雪人里 17 个围红围巾 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 第一个月的小雪球和第五个月的大雪球 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 企鹅站在停下的雪球旁 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一个比一个大的雪球，第三个上站着企鹅 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 企鹅在左边推着雪球 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 雪球的半径由 `snowball_shapes` 按数的平方根算出，面才是数。
