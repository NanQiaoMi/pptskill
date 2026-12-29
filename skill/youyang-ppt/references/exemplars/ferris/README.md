# 范例页库：`ferris`（摩天轮）

- **风格 DNA**：[`references/styles/ferris.md`](../../styles/ferris.md) ｜ **预设**：[`references/style-presets/ferris.json`](../../style-presets/ferris.json)
- **虚拟连贯题材**：《再上一格：小游乐园的一年》（乐园与数字均为虚构）。
- **核心设计示范**：从差一格到顶，到转完一圈回到地面；一个座舱是一个，转过多少角度就是走了多少。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一座大轮，橙色座舱停在第五格 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一段很大的轮圈，只亮一盏灯 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四座小轮子，转过多少是几成 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一个座舱是一个，五个橙的 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 一座轮子，左边白天右边夜里 | 满 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 清晨，一个座舱 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一段轮圈上四个季节 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 座舱落地，门开着 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 角度、座舱数和灯数都由 `ferris_shapes` 按数算出。
