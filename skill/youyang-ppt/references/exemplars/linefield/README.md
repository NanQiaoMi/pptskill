# 范例页库：`linefield`（线场）

- **风格 DNA**：[`references/styles/linefield.md`](../../styles/linefield.md) ｜ **预设**：[`references/style-presets/linefield.json`](../../style-presets/linefield.json)
- **虚拟连贯题材**：《又醒了：一个人和凌晨三点的四十二天》（人物与分钟数均为虚构）。
- **核心设计示范**：整套是同一片线场。平的地方是睡着，弯起来的地方是醒着；拱多高、抖多大就是分钟数。字都住在线让开的空处。全部为矢量。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 线场拱成一张仰卧的侧脸，眼睛是唯一的红 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 线变粗，浮出一个 3；深色反转 | 满 |
| 03 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 六条线是被子，标题是躺着的人 | 静 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 拱多高就是多少分钟，数字住在拱里 | 满 |
| 05 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 七组线一组遮一组，字住在线让开的空处 | 满 |
| 06 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 竖线被左右推开，深度就是分钟数 | 满 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 抖动从 52 收到 8 | 满 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 只剩五条线，字写在线之间 | 静 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。
