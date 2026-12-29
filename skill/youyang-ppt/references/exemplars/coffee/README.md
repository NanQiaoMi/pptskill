# 范例页库：`coffee`（手冲咖啡）

- **风格 DNA**：[`references/styles/coffee.md`](../../styles/coffee.md) ｜ **预设**：[`references/style-presets/coffee.json`](../../style-presets/coffee.json)
- **虚拟连贯题材**：《滤到最后，才是精华：一千条线索留下 86 位客户》（项目与数字均为虚构）。
- **核心设计示范**：从往下倒水到端上一大杯，一直在同一张柜台上。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 深咖啡底上，手冲壶往滤杯里倒水，咖啡滴进玻璃壶 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 三颗放大的咖啡豆 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四层漏斗，从一千到八十六 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一百颗豆子里九颗亮着 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边一堆豆子，右边一杯热咖啡 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 手冲壶高高地往杯子里倒水 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四只杯子，壶正倒第三杯 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 一大杯冒着热气的咖啡 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 漏斗每层的宽由 `coffee_shapes` 按数算出。
