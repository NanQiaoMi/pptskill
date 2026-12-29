# 范例页库：`paperlight`（纸雕光影）

- **风格 DNA**：[`references/styles/paperlight.md`](../../styles/paperlight.md) ｜ **预设**：[`references/style-presets/paperlight.json`](../../style-presets/paperlight.json)
- **虚拟连贯题材**：《山里的夜读屋》（虚构的公益图书室，数字均为虚构）。
- **核心设计示范**：一层纸一步，越往里越亮；第 1 页灯在最深处，最后一页门开在面前。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 六层纸，一盏灯 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 月亮和三道坡 | 轻 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 门洞面积就是人数 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 五十二扇窗，暗三扇 | 满 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 两晚和七晚 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 翻开书，站起一片林子 | 满 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四道坡，一步一道 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 门开着，光在地上 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 `paper_shapes.py areas` 量过门洞面积。
