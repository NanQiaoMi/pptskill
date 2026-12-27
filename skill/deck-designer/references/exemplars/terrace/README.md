# 范例页库：`terrace`（梯田）

- **风格 DNA**：[`references/styles/terrace.md`](../../styles/terrace.md) ｜ **预设**：[`references/style-presets/terrace.json`](../../style-presets/terrace.json)
- **虚拟连贯题材**：《一层一层来：一个村子种了四十年》（村子、亩产与年数均为虚构）。
- **核心设计示范**：一块田是一年，一级多高就是收多少，水面多宽就是还剩多少。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 满坡的田，空着的天 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 走到秧苗跟前 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一级多高就是收多少 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一块田是一年 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一面坡，两个季节 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 薄雾里一只白鹭 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 水往下走，越走越窄 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 每块田里一个月亮 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 块数、高度和水面的宽都由 `terrace_shapes` 按数算出。
