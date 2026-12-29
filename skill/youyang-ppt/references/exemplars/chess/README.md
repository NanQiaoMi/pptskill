# 范例页库：`chess`（棋局）

- **风格 DNA**：[`references/styles/chess.md`](../../styles/chess.md) ｜ **预设**：[`references/style-presets/chess.json`](../../style-presets/chess.json)
- **虚拟连贯题材**：《下一步：一场价格战怎么应》（公司、客户与数字均为虚构）。
- **核心设计示范**：一格是一家，走多远就是降了多少，全套跟着一枚白兵走到底。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一枚白兵对着整个黑方 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 推近到一枚马 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 走多远就是降了多少 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一格是一家，红的走了 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 倒下的国王，站着的车 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一枚红兵 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 车、象、马、王，四步 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 小兵的影子是皇后 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 格数、距离和透视都由 `chess_shapes` 按数算出。
