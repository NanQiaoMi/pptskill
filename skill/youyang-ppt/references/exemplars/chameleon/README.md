# 范例页库：`chameleon`（变色龙）

- **风格 DNA**：[`references/styles/chameleon.md`](../../styles/chameleon.md) ｜ **预设**：[`references/style-presets/chameleon.json`](../../style-presets/chameleon.json)
- **虚拟连贯题材**：《换个地方，换身颜色：一家店进四个市场》（项目与数字均为虚构）。
- **核心设计示范**：从跨过三块颜色到换了另外三块，一直是同一只变色龙。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 奶油底上，一只变色龙跨过蓝绿、橙、紫三条色块，身体跟着换色 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 放大的变色龙头，站在蓝绿色块上 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四块高低不同的色块，曼谷最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 二十四格变色龙里 18 格有颜色 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边绿的没变，右边跟着地面变成橙的 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一只绿变色龙伸出长舌头去够小虫 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四块颜色，变色龙走到第三块 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 变色龙在左边跨过绿、蓝绿、橙三块 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 身体换色的位置由 `chameleon_shapes` 按色块的边算出。
