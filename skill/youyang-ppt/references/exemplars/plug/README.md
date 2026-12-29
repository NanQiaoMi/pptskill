# 范例页库：`plug`（插线板）

- **风格 DNA**：[`references/styles/plug.md`](../../styles/plug.md) ｜ **预设**：[`references/style-presets/plug.json`](../../style-presets/plug.json)
- **虚拟连贯题材**：《插上这头，那头就亮：接好一个系统，三个部门都能用》（公司与数字均为虚构）。
- **核心设计示范**：从一个插头点亮一盏灯，到四个都插上、全都亮了。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 插线板上的插头连着一盏亮着的台灯 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 插头对着插孔的特写 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四盏路灯，总部最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 二十四盏灯里 18 盏亮着 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 黑着的台灯和亮着的台灯 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一个没插上的插头 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一步亮一盏灯 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 四个插头都插上，四盏灯都亮 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 路灯的高低由 `plug_shapes` 按数算出。
