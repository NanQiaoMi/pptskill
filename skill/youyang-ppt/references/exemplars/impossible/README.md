# 范例页库：`impossible`（矛盾空间）

- **风格 DNA**：[`references/styles/impossible.md`](../../styles/impossible.md) ｜ **预设**：[`references/style-presets/impossible.json`](../../style-presets/impossible.json)
- **虚拟连贯题材**：《三样都要，图上才有：又快又好又省，先放下一样》（项目与数字均为虚构）。
- **核心设计示范**：封面三根梁首尾相扣；结尾淡掉一根，剩下两根还立着。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 桃色底上一个巨大的不可能三角，三根梁上写着快、好、省 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 三根立柱被一道横梁一前一后穿过 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五根柱子比高矮，天天催那根最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 三十六个小三角里 29 个有颜色 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边十级台阶，右边四级台阶 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一圈首尾相接的楼梯，上面停着一颗红球 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四块一块比一块高的立方体，第三块上停着球 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 淡掉一根梁的大三角 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 柱子的高、三角的三根梁由 `impossible_shapes` 算出。
