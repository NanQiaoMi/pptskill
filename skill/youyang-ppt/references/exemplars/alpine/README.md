# 范例页库：`alpine`（雪山）

- **风格 DNA**：[`references/styles/alpine.md`](../../styles/alpine.md) ｜ **预设**：[`references/style-presets/alpine.json`](../../style-presets/alpine.json)
- **虚拟连贯题材**：《翻过这座山：一支业余登山队的三年》（人名、山名与海拔均为虚构）。
- **核心设计示范**：山尖多高数就多大，营地搭在真实的高度上，一个小人是一个人。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 索道连着字和山 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 树干夹出一条路 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 山尖的高度就是数 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一个小人是一个人 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一座山，两条路线 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一道雪坡，一个人 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一步一个高度 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 天黑灯亮，人回来了 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 高度、位置和个数都由 `alpine_shapes` 按数算出。
