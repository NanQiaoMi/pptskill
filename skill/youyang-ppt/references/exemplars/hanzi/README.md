# 范例页库：`hanzi`（汉字造像）

- **风格 DNA**：[`references/styles/hanzi.md`](../../styles/hanzi.md) ｜ **预设**：[`references/style-presets/hanzi.json`](../../style-presets/hanzi.json)
- **虚拟连贯题材**：《先跑起来》（青湖夜跑团，人名、人数与时间均为虚构）。
- **核心设计示范**：字就是画。一个“人”字是一个人，红色一直是第一个人；大字是图形，不可直接改字，标题和说明是真字。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 标题住在字的空处 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 整页反相，一大一小两个字 | 静 |
| 03 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 字拆成两半，空处写标题 | 满 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 六十四个字站成 64 | 中 |
| 05 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 像“众”一样越堆越高 | 中 |
| 06 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 字的格子里站人，两边同样大小 | 中 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 人、从、众，红的一直是第一个 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | “人”换成“入”，首尾呼应 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。
