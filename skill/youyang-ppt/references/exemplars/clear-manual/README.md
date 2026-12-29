# 范例页库：`clear-manual`（清晰手册）

- **风格 DNA**：[`references/styles/clear-manual.md`](../../styles/clear-manual.md) ｜ **预设**：[`references/style-presets/clear-manual.json`](../../style-presets/clear-manual.json)
- **虚拟连贯题材**：《一把能修的椅子 · 维修手册》（产品与数据均为虚构）。
- **核心设计示范**：八页是同一把椅子、同一个立体模型。橙色只给该动的那一块，全部为矢量。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 沿自己的轴拆开，只亮一块 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 最小的零件画到最大 | 满 |
| 03 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 零件摊开，数得清 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一条尺寸线拆开一个数 | 轻 |
| 05 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 用量长度的画法量年数 | 轻 |
| 06 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一个模型，橙色多少不同 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 视角不动，只动零件 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 封面拆开，结尾合上 | 中 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。
