# 范例页库：`bowling`（保龄球）

- **风格 DNA**：[`references/styles/bowling.md`](../../styles/bowling.md) ｜ **预设**：[`references/style-presets/bowling.json`](../../style-presets/bowling.json)
- **虚拟连贯题材**：《还剩两个，再补一球：开业前十件事，办完八件》（店铺与数字均为虚构）。
- **核心设计示范**：从还剩两个到摆好下一局，一个瓶就是一件事。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 两个瓶站着，八个倒下，一颗球滚来 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 两个球瓶的特写 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四个球瓶，东区最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 31 个倒下，9 个站着 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 散着的瓶和对准的球 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 滚动的球 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一步倒一个瓶 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 十个瓶重新摆好 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 倒几个、站几个由 `bowling_shapes` 按数画出。
