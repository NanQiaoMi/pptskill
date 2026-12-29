# 范例页库：`flapboard`（翻牌屏）

- **风格 DNA**：[`references/styles/flapboard.md`](../../styles/flapboard.md) ｜ **预设**：[`references/style-presets/flapboard.json`](../../style-presets/flapboard.json)
- **虚拟连贯题材**：《准点出发：一个新产品的发布时刻表》（产品、城市与数字均为虚构）。
- **核心设计示范**：先看屏，再上站台，最后车开走；一行是一件事，亮多长是多少。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一整块屏，四个大字 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 走到站台，第一站 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 亮多长就是多少 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一块是一天，剩三十八天 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边说过就散，右边一盏红灯 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一块翻到一半的牌 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 立、招、试、开 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 车来了，下一班三月 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 块数和长度都由 `flap_shapes` 按数算出。
