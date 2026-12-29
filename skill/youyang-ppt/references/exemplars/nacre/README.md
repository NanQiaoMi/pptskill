# 范例页库：`nacre`（螺钿漆器）

- **风格 DNA**：[`references/styles/nacre.md`](../../styles/nacre.md) ｜ **预设**：[`references/style-presets/nacre.json`](../../style-presets/nacre.json)
- **虚拟连贯题材**：《一只漆盒，四十天》（作坊、天数与片数均为虚构）。
- **核心设计示范**：一片贝是一个，磨到哪里亮到哪里，金色只给要强调的。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 尾羽从标题下面铺过去 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一片贝交代整套的颜色 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一瓣是一天 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 真的有 286 片 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一只蝴蝶，磨多少亮多少 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 翅膀托住一句话 | 满 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 同一只盒子走四步 | 轻 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 朱漆只用一次 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 片数由 `nacre_shapes.py` 的 `pieces` 核对。
