# 范例页库：`laundry`（晾衣绳）

- **风格 DNA**：[`references/styles/laundry.md`](../../styles/laundry.md) ｜ **预设**：[`references/style-presets/laundry.json`](../../style-presets/laundry.json)
- **虚拟连贯题材**：《干了的，先收回来：七件事，三件可以收了》（团队与数字均为虚构）。
- **核心设计示范**：从挂出来到收进筐里，不滴水了才算好。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 绳子上七件衣服，四件还在滴水 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一件滴水的 T 恤 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四条毛巾，牛仔裤那条最长 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 十二只干了，八只还滴水 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 一筐乱堆的和挂开的三件 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一件滴水的衬衫 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一步少滴一滴 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 叠好的一筐和空绳子 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 滴几滴、垂多长由 `laundry_shapes` 按数画出。
