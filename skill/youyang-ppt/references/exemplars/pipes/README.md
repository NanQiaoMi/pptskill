# 范例页库：`pipes`（水管）

- **风格 DNA**：[`references/styles/pipes.md`](../../styles/pipes.md) ｜ **预设**：[`references/style-presets/pipes.json`](../../style-presets/pipes.json)
- **虚拟连贯题材**：《水没到，先找漏的：一百个人漏在哪》（数字均为虚构）。
- **核心设计示范**：封面三根管里有一节在漏；结尾龙头接满一杯水。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 黄墙上三根粗水管，蓝管中间一节在滴水 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 立管上一个大红手轮 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一条水管四处漏水，填资料漏得最多，最后剩 33 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一百滴水里前 41 滴是蓝的 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边五道弯的绿管，右边一根直的蓝管 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一个大绿龙头下面一滴水 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一条水管，水流到第三节接口，上面有红手轮 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 龙头把一杯水接到八成满 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 水管的拐弯、接口和水滴由 `pipes_shapes` 算出，漏掉的和留下的在脚本里核对过，正好一百。
