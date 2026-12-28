# 范例页库：`billiards`（台球）

- **风格 DNA**：[`references/styles/billiards.md`](../../styles/billiards.md) ｜ **预设**：[`references/style-presets/billiards.json`](../../style-presets/billiards.json)
- **虚拟连贯题材**：《绕一下，照样进：丢掉的大客户，七周谈回来》（客户与数字均为虚构）。
- **核心设计示范**：从直路被挡到绕一库打进，一颗球是一件，走多远是多少。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一库翻袋，七格七周 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一颗球停在袋口，大特写 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四颗球从同一条线滚出去 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 四框球，六颗蓝的 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 两张整台：一张被挡，一张进了 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 平视台面，一盏灯两颗球 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一颗球碰三次库进袋 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 同一张台子，六颗球重新摆好 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 路线、路程和球数都由 `billiards_shapes` 按数算出。
