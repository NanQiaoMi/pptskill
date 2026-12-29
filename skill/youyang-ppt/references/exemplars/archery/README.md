# 范例页库：`archery`（射箭）

- **风格 DNA**：[`references/styles/archery.md`](../../styles/archery.md) ｜ **预设**：[`references/style-presets/archery.json`](../../style-presets/archery.json)
- **虚拟连贯题材**：《偏了三环，往回收收：六次销售预测的复盘》（公司与数字均为虚构）。
- **核心设计示范**：从平均偏三环到只偏一环，脱靶的也捡回来。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 五支上靶，一支在草里 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 草丛里扎着那支箭 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五条靶纸，西南最远 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 虚线圈就是平均 | 满 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 散的一只，聚的一只 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一支箭，横过草地 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四只靶，一轮比一轮准 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 箭拔下来，孔还在 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 箭的落点都由 `archery_shapes` 按环数算出。
