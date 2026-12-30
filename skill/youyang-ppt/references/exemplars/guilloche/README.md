# 范例页库：`guilloche`（钞纹细刻）

- **风格 DNA**：[`references/styles/guilloche.md`](../../styles/guilloche.md) ｜ **预设**：[`references/style-presets/guilloche.json`](../../style-presets/guilloche.json)
- **虚拟连贯题材**：《一家茶铺的十二年账本》（店铺、人物与数字均为虚构）。
- **核心设计示范**：只用线：线的根数是数量，线的粗细是明暗；全套一红一绿。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 三圈团花，中间一个数 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 线排成的水 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一根线是十位老客 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一百枚花，空三个圈 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一个架子，一罐和十二罐 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 刻线画出来的茶壶 | 满 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一枚花越织越密 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 一张请人喝茶的券 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 `engrave_shapes.py threads` 数过织带的线。
