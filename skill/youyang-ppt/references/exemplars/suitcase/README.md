# 范例页库：`suitcase`（行李箱）

- **风格 DNA**：[`references/styles/suitcase.md`](../../styles/suitcase.md) ｜ **预设**：[`references/style-presets/suitcase.json`](../../style-presets/suitcase.json)
- **虚拟连贯题材**：《装不下，就留一件：十个需求，这一版带九个》（产品与数字均为虚构）。
- **核心设计示范**：从摊开到合上，箱子里几件就是这次做几件。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 摊开的行李箱装着九件，草帽留在外面 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 行李箱一角 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四只箱子，妈妈那只最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 二十四格装了十八件 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 鼓包的箱子和合得上的箱子 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一顶草帽 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一步多放一层 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 合上的红箱子 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 件数和高矮由 `suitcase_shapes` 按数画出。
