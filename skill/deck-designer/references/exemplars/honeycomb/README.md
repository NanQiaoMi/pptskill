# 范例页库：`honeycomb`（蜂巢）

- **风格 DNA**：[`references/styles/honeycomb.md`](../../styles/honeycomb.md) ｜ **预设**：[`references/style-presets/honeycomb.json`](../../style-presets/honeycomb.json)
- **虚拟连贯题材**：《还差七格，就满了：一百篇操作手册写到了哪儿》（团队与数字均为虚构）。
- **核心设计示范**：从先去采到月底封盖，一格是一篇，蜜多高是写好了多少。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 手提一框巢脾，空七格 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一只蜂的大特写 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 蜜多高就写好了多少 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一只蜂是一个人，淡的没来 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边飞四朵花，右边直奔一朵 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一根蜜棒，一线蜜 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 采、割、摇、装 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 蜂箱盖好，七只蜂飞回来 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 格数、蜜面和蜂数都由 `honeycomb_shapes` 按数算出。
