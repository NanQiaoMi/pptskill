# 范例页库：`toothpaste`（牙膏）

- **风格 DNA**：[`references/styles/toothpaste.md`](../../styles/toothpaste.md) ｜ **预设**：[`references/style-presets/toothpaste.json`](../../style-presets/toothpaste.json)
- **虚拟连贯题材**：《从后往前，再挤一挤：十项成本》（公司与数字均为虚构）。
- **核心设计示范**：从挤出来到盖上盖子，一格是一份开销。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 牙膏挤在牙刷上 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 卷起来的管尾 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四支，最长的是红的 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 四支卷到了头 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 中间捏和尾巴卷 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 最后一点 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一步多卷一格 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 盖好了的一支 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 长度和格数由 `toothpaste_shapes` 按数算出。
