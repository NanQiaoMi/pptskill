# 范例页库：`octopus`（章鱼）

- **风格 DNA**：[`references/styles/octopus.md`](../../styles/octopus.md) ｜ **预设**：[`references/style-presets/octopus.json`](../../style-presets/octopus.json)
- **虚拟连贯题材**：《八只手，各忙一件：八个岗位怎么分》（公司与数字均为虚构）。
- **核心设计示范**：从八只手都满着到空出两只，一直是同一只章鱼。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 珊瑚色的章鱼八只手各拿一样东西 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 放大的章鱼的脸 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四只伸出水面的手，客服最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 二十四只小章鱼里 19 只是珊瑚色 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边东西堆在地上，右边章鱼一手一件 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一只绕了个圈的章鱼手 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 手里东西越来越多的章鱼 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 章鱼在左边，空出两只手 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 手伸多高由 `octopus_shapes` 按数算出，章鱼永远是八只手。
