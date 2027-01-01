# 范例页库：`clippings`（剪报拼字）

- **风格 DNA**：[`references/styles/clippings.md`](../../styles/clippings.md) ｜ **预设**：[`references/style-presets/clippings.json`](../../style-presets/clippings.json)
- **虚拟连贯题材**：《用户的原话，一字没改：一百条差评》（评论与数字均为虚构）。
- **核心设计示范**：封面九个字一张张贴上墙；结尾墙上还空着八个位置，等下周贴满。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 大红墙上九张手剪纸片拼出用户的原话一字没改 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一张挖了三个洞的报纸和一把剪刀 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五张大小不一的纸片，写着慢、贵、乱、吵、丑 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 六十张小纸片里前 37 张有颜色 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边一份周报，右边三张纸片拼出卡死了 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一把张开的剪刀对着一条写着等了半天没反应的纸 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四张纸越贴越满，第三张是白的 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 一面贴了十六张、还空着八张的墙 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 纸片的歪边和面积由 `clippings_shapes` 算出。
