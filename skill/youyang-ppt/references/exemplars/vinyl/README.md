# 范例页库：`vinyl`（唱片）

- **风格 DNA**：[`references/styles/vinyl.md`](../../styles/vinyl.md) ｜ **预设**：[`references/style-presets/vinyl.json`](../../style-presets/vinyl.json)
- **虚拟连贯题材**：《慢慢转起来：一家唱片店的第十年》（店名、人物与数字均为虚构）。
- **核心设计示范**：一圈一圈，放到哪就停在哪，全套是一张唱片从 A 面放到翻面。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一张大唱片，彩带拐一个弯 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 唱片升起来，彩虹是光 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一摞多高就是多少 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 放到六成二，唱针停在那儿 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边碎，右边整 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一张唱片的一角 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 收、洗、听、卖 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 从封套里抽出来，翻面 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 圈数、高度和唱针位置都由 `vinyl_shapes` 按数算出。
