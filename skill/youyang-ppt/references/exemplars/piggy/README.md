# 范例页库：`piggy`（存钱罐）

- **风格 DNA**：[`references/styles/piggy.md`](../../styles/piggy.md) ｜ **预设**：[`references/style-presets/piggy.json`](../../style-presets/piggy.json)
- **虚拟连贯题材**：《每周一枚，攒出一年：每周省 500 元》（小店与数字均为虚构）。
- **核心设计示范**：从攒到六成到攒满，存钱罐一直是同一只。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 粉色存钱罐的窗口装到六成，一枚硬币正落进去 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一枚大硬币卡在投币口 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四摞高低不同的硬币，外卖那摞最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 五十二个位置里有 38 枚金币 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 空的存钱罐和装到一半的存钱罐 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一杯咖啡的影子和一枚硬币 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一只比一只满的存钱罐 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 装满的存钱罐在左边 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 窗口里装到几成、硬币摞多高由 `piggy_shapes` 按数算出。
