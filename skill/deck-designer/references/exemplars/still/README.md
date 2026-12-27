# 范例页库：`still`（静物）

- **风格 DNA**：[`references/styles/still.md`](../../styles/still.md) ｜ **预设**：[`references/style-presets/still.json`](../../style-presets/still.json)
- **虚拟连贯题材**：《停窑的夏天：北窗陶铺这一年》（件数、尺寸与时刻均为虚构）。
- **核心设计示范**：东西多高数就多大，影子多长就是几点钟，一只杯子是一个。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一桌七件，只有一件红 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一只出血的大罐 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 器物的高度就是件数 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一只杯子是一个 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一只罐的两个高度 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 桌上只有一只碗 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 影子就是钟 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 窗光里的影子 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 器物的高度、影子的长短由 `still_shapes` 按数算出。
