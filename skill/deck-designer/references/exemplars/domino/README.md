# 范例页库：`domino`（多米诺）

- **风格 DNA**：[`references/styles/domino.md`](../../styles/domino.md) ｜ **预设**：[`references/style-presets/domino.json`](../../style-presets/domino.json)
- **虚拟连贯题材**：《拦在第五张：一次停电的连锁反应》（蛋糕店与数字均为虚构）。
- **核心设计示范**：从倒了四张到重新摆好，一张牌是一个，第几张就有几点。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 倒了四张，第五张拦住 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 第一张的特写 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 倒下几张就是几 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 三十六张里倒四张 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 抽走一张，只倒三张 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一张斜着的牌 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 看、抽、扶、摆 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 同一条路，重新站好、五张空一格 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 倒牌的角度、张数和影子都由 `domino_shapes` 算出。
