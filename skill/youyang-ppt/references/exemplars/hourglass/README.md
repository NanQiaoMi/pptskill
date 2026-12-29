# 范例页库：`hourglass`（沙漏）

- **风格 DNA**：[`references/styles/hourglass.md`](../../styles/hourglass.md) ｜ **预设**：[`references/style-presets/hourglass.json`](../../style-presets/hourglass.json)
- **虚拟连贯题材**：《还剩三层，别急着翻：一个十周项目的最后三周》（项目与数字均为虚构）。
- **核心设计示范**：从还剩三层到漏完翻面，一层是一周。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 上三下七，影子落在墙上 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 细腰特写，一线沙 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四根管子，加起来五周 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 半只大沙漏，三层悬着 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 差两层的两只沙漏 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 放倒了，沙停住 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一周一层，漏完为止 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 漏空的沙漏，喝完的咖啡 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 沙面高度都由 `hourglass_shapes` 按面积算出。
