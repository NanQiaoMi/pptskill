# 范例页库：`memphis`（孟菲斯）

- **风格 DNA**：[`references/styles/memphis.md`](../../styles/memphis.md) ｜ **预设**：[`references/style-presets/memphis.json`](../../style-presets/memphis.json)
- **虚拟连贯题材**：《歪一点，才好玩：创意组下半年的提案》（项目与数字均为虚构）。
- **核心设计示范**：封面五条怪腿顶起一块板；结尾五块怪积木自己叠成一摞。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 歪着的黄桌板被五条花纹不同的腿顶住，标题写在板上 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 锯齿花的斜板上停着球、方块和三角 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五块花纹不同的积木比高矮，闲聊最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 四十块小积木里五块有花纹 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边排整齐的十六个浅块，右边四块怪积木叠成一摞 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一排浅方块里一块歪着的橙色积木 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 积木一步多叠一块，第三步叠了三块 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 青底上五块歪积木叠成一摞 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 花纹、侧面和歪的角度由 `memphis_shapes` 算出。
