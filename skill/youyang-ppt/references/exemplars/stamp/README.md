# 范例页库：`stamp`（邮票）

- **风格 DNA**：[`references/styles/stamp.md`](../../styles/stamp.md) ｜ **预设**：[`references/style-presets/stamp.json`](../../style-presets/stamp.json)
- **虚拟连贯题材**：《寄给三年后：一份写给自己的计划》（公司、城市与数字均为虚构）。
- **核心设计示范**：一枚是一件事，盖了戳就是办完了，全套讲一封信从写到投。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 四枚邮票，一个邮戳 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一封还没写地址的信 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一条多长就是开了几家 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一枚是一件，盖戳的办完了 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 一地碎纸，一封封好的信 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一枚盖了戳的火车 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四个邮戳连成一条路 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 一个红邮筒 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 枚数、长度和齿孔都由 `stamp_shapes` 按数算出。
