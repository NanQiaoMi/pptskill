# 范例页库：`amphora`（希腊陶瓶）

- **风格 DNA**：[`references/styles/amphora.md`](../../styles/amphora.md) ｜ **预设**：[`references/style-presets/amphora.json`](../../style-presets/amphora.json)
- **虚拟连贯题材**：《长跑的人，不看第一圈：十二家店五年账》（店铺与数字均为虚构）。
- **核心设计示范**：封面三个人同跑；结尾月桂冠里只有一个，等着明年再跑一圈。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 两道回纹中间三个黑色长跑手 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一只黑边圆盘，里面一个长跑手 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一只双耳陶瓶，瓶身四圈人分别是 12、9、5、3 个 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 十二个长跑手里 3 个是黑的 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边四根石柱越来越矮，右边四根差不多高 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一个长跑手的上半身 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四个人接力，第三个举着火把 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 月桂冠里一个长跑手 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 人物、回纹和瓶身由 `amphora_shapes` 算出，瓶上每圈几个人按数画。
