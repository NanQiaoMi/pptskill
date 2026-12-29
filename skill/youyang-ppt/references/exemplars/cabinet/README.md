# 范例页库：`cabinet`（药柜）

- **风格 DNA**：[`references/styles/cabinet.md`](../../styles/cabinet.md) ｜ **预设**：[`references/style-presets/cabinet.json`](../../style-presets/cabinet.json)
- **虚拟连贯题材**：《对症，再抓药：一次客诉整改的复盘》（公司与数字均为虚构）。
- **核心设计示范**：从先别开方到方子留下，一格是一步，一罐多满是多少。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一面药柜，只拉开一格 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一格很大的抽屉，还关着 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一罐多满就是多少 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一格是一步，六格拉开 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边乱堆十三包，右边只一包 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一碗热药 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 问、抓、煎、服 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 六包药堆成小山 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 格数和罐里的高度都由 `cabinet_shapes` 按数算出。
