# 范例页库：`harbor`（港口）

- **风格 DNA**：[`references/styles/harbor.md`](../../styles/harbor.md) ｜ **预设**：[`references/style-presets/harbor.json`](../../style-presets/harbor.json)
- **虚拟连贯题材**：《一箱一箱运出去：跨境业务的第六年》（公司、航线与数字均为虚构）。
- **核心设计示范**：从正在装船到满舱出发，一箱是一单，一摞多高是多少。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 吊机正放下一只红箱子 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 夜里的灯塔 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一摞多高就是多少 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一箱是一单，三个位还空着 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边一堆散货，右边一整箱 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 海面上很小的一艘船 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 装、吊、运、卸 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 满舱，迎面开来 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 箱数和高度都由 `harbor_shapes` 按数算出。
