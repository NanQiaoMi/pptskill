# 范例页库：`cyanotype`（蓝晒）

- **风格 DNA**：[`references/styles/cyanotype.md`](../../styles/cyanotype.md) ｜ **预设**：[`references/style-presets/cyanotype.json`](../../style-presets/cyanotype.json)
- **虚拟连贯题材**：《晒足一下午：一座植物园的标本手记》（张数、分钟与重晒比例均为虚构）。
- **核心设计示范**：压过的地方留白，晒得越久蓝得越深，只有蓝和白。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一片深蓝托出白影 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一片叶放大到出血 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一格多宽就晒了多久 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 真的有三十六枚 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一朵花，虚和实 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一张纸一根羽毛 | 中 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 同一片叶子走四步 | 轻 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 晾在绳上的三张 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 格子的宽度由 `cyanotype_shapes.exposure` 按数画出，量过与数一致。
