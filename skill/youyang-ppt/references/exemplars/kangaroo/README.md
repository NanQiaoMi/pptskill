# 范例页库：`kangaroo`（袋鼠）

- **风格 DNA**：[`references/styles/kangaroo.md`](../../styles/kangaroo.md) ｜ **预设**：[`references/style-presets/kangaroo.json`](../../style-presets/kangaroo.json)
- **虚拟连贯题材**：《一跳，比一跳远：四个季度从 1 百万到 4 百万》（项目与数字均为虚构）。
- **核心设计示范**：从第四跳到明年的下一跳，一直是同一只袋鼠往右跳。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 草绿底上，一只袋鼠跳在半空，身后四道弧线一道比一道长 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 放大的袋鼠上半身，口袋里探出一只小袋鼠 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四只袋鼠，四季度那只跳得最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 二十四只袋鼠里 20 只有颜色 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边贴着地小步挪，右边一大步跳起来 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一道横贯整页的弧线，袋鼠在右边 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一条地上四道弧线，袋鼠跳在第三道 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 袋鼠在左边跳起来，前面一大段空地 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 弧线的长短由 `kangaroo_shapes` 按数算出。
