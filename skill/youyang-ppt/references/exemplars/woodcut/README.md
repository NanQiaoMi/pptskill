# 范例页库：`woodcut`（木刻版画）

- **风格 DNA**：[`references/styles/woodcut.md`](../../styles/woodcut.md) ｜ **预设**：[`references/style-presets/woodcut.json`](../../style-presets/woodcut.json)
- **虚拟连贯题材**：《守灯人：北角灯塔，四十一年》（人物、地点与数据均为虚构）。
- **核心设计示范**：黑是夜，刻掉的地方是光，红只有那盏灯。八页都用这一套含义，全部为矢量。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 标题写在刻出来的光里 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 多刻一层，就是雾 | 满 |
| 03 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 只画光落在谁身上 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一刀一年，数得出来 | 中 |
| 05 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 柱高是数据，刀痕是原因 | 轻 |
| 06 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一座塔，只差有没有光 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四幅越刻越亮 | 轻 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 封面反过来，就是天亮 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。
