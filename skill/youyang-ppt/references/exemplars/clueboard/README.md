# 范例页库：`clueboard`（线索墙）

- **风格 DNA**：[`references/styles/clueboard.md`](../../styles/clueboard.md) ｜ **预设**：[`references/style-presets/clueboard.json`](../../style-presets/clueboard.json)
- **虚拟连贯题材**：《线拉起来，都指向它：仓库三次延误》（事件与数字均为虚构）。
- **核心设计示范**：封面四根线都拉到一张黄卡；结尾只剩一根线、一张黄卡，写着要改的那个时刻。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 软木墙上四张照片的红线都拉到一张写着交接班的黄卡 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一根红线拴着一颗大红图钉 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 三十一颗图钉各拉一根线到五张原因卡，交接班最多 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 三十一颗图钉里 19 颗红的串在一根线上 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边一团乱线，右边七根线都拉到黄卡 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一张大照片，里面是一只钟 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四张照片，红线拉到第三张 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 一张门的照片连着一张写着晚 8 点的黄卡 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 照片、图钉和线的位置由 `clueboard_shapes` 算出，31 次按五个原因加过总数。
