# 范例页库：`surge`（海浪）

- **风格 DNA**：[`references/styles/surge.md`](../../styles/surge.md) ｜ **预设**：[`references/style-presets/surge.json`](../../style-presets/surge.json)
- **虚拟连贯题材**：《一船货，过三道浪》（船、浪高与箱数均为虚构）。
- **核心设计示范**：浪高、吃水和箱数都从图里量得出来，红色只给船和最要紧的数。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 浪尖停在标题旁边 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一条弧线带出整页 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 三道浪一把尺 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 真的漂着十二箱 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一条水面比深浅 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 小船和鲸比大小 | 满 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一道浪走完四步 | 轻 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 朝霞只用一次 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 浪高由 `surge_shapes.curl` 的 `h` 决定，从水面量起。
