# 范例页库：`tangram`（七巧板）

- **风格 DNA**：[`references/styles/tangram.md`](../../styles/tangram.md) ｜ **预设**：[`references/style-presets/tangram.json`](../../style-presets/tangram.json)
- **虚拟连贯题材**：《拼起来，才像样：七个小组的第一年》（公司、小组与数字均为虚构）。
- **核心设计示范**：从散着到拼好，再换个拼法，全套就是同样的七块。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 七块拼成一只猫 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 七块散在桌上 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 切多大，就占多少 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一块是一件事，空着的看得见 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边散着，右边是船 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 小方块变成一条鱼 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 大、中、小、合 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 换个拼法，成了房子 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 面积、块数和造型都由 `tangram_shapes` 按数算出。
