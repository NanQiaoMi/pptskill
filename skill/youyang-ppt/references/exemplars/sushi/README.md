# 范例页库：`sushi`（回转寿司）

- **风格 DNA**：[`references/styles/sushi.md`](../../styles/sushi.md) ｜ **预设**：[`references/style-presets/sushi.json`](../../style-presets/sushi.json)
- **虚拟连贯题材**：《看准了，再伸手：一个产品组的季度需求怎么挑》（团队与数字均为虚构）。
- **核心设计示范**：从先看一圈到吃完再看，一碟是一个需求。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 带子绕过来，五个空圈五只空碟 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一贯三文鱼特写 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四摞碟子一季比一季矮 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 两条带子，十二个位子 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 十一碟堆满，五碟吃空 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一只空碟，一双筷子 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 摆、标、拿、收 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 五只空碟，一杯茶 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 位子、碟数和高低都由 `sushi_shapes` 按数算出。
