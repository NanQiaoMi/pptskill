# 范例页库：`flock`（鸟群）

- **风格 DNA**：[`references/styles/flock.md`](../../styles/flock.md) ｜ **预设**：[`references/style-presets/flock.json`](../../style-presets/flock.json)
- **虚拟连贯题材**：《天黑前数完：芦口湿地观鸟队的一个秋天》（地名、只数与日期均为虚构）。
- **核心设计示范**：一只鸟就是一个，画了多少只就是多少；最要紧的那只或那群是红的。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一千四百只卷过落日 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一只出血的大雁 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一群有多大，数就有多大 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 停在电线上，一只是一只 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一片滩，六十和六百 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一整片空天，一只鸟 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 起飞、列队、歇脚、到湖口 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 天黑了，落下一根羽毛 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 鸟由 `flock_shapes` 按数生成，互不相碰，测试会从 SVG 里数回来。
