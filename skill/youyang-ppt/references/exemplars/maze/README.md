# 范例页库：`maze`（迷宫）

- **风格 DNA**：[`references/styles/maze.md`](../../styles/maze.md) ｜ **预设**：[`references/style-presets/maze.json`](../../style-presets/maze.json)
- **虚拟连贯题材**：《弯再多，也有出口：把采购流程走一遍》（项目与数字均为虚构）。
- **核心设计示范**：封面红线还在里面拐；结尾从右边的口子走了出来。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 占满全页的圆迷宫，一条红线拐着弯走进正中，标题写在中间 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 放大的迷宫一角，红线走到一半停住 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五座立着的迷宫，采购那座最高，里面有红线 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 三十座小迷宫里七座有红线 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边绕着走的迷宫，右边拆了墙直着走出去 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一条横着的长迷宫，走错的岔路是白的，走对的是红的 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 同一座迷宫，红线一步比一步深，第三步走了出来 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 红线从迷宫右边的口子走出来，箭头指着标题 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 每座迷宫都由 `maze_shapes` 挖通并求出唯一的路，步数和弯数是数出来的。
