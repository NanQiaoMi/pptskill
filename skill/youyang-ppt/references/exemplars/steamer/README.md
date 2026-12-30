# 范例页库：`steamer`（蒸笼）

- **风格 DNA**：[`references/styles/steamer.md`](../../styles/steamer.md) ｜ **预设**：[`references/style-presets/steamer.json`](../../style-presets/steamer.json)
- **虚拟连贯题材**：《趁热，端上桌：新菜单上线的头三个月》（餐厅与数字均为虚构）。
- **核心设计示范**：从盖着盖试菜到摆满一桌，一笼是一份，一摞多高是多少。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 三摞蒸笼冒着汽，一只茶壶 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一只盖着盖的大蒸笼 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一摞多高就是多少 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一笼是一单，三个空圈 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边三盘凉菜，右边三笼热的 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 刚出笼的一只烧卖 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 揉、包、蒸、端 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 从上往下看一整桌 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 笼数和高度都由 `steamer_shapes` 按数算出。
