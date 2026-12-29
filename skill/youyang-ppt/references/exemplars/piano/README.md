# 范例页库：`piano`（钢琴）

- **风格 DNA**：[`references/styles/piano.md`](../../styles/piano.md) ｜ **预设**：[`references/style-presets/piano.json`](../../style-presets/piano.json)
- **虚拟连贯题材**：《先弹准一个音：新团队的头一百天》（团队与数字均为虚构）。
- **核心设计示范**：从先调音到一起开始，一个键是一件，弦多长是多少。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一架三角钢琴，只按下一个键 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一排琴键，一个红的 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 弦多长就是多少 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一个白键是一件，三个红的 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边琴谱散一地，右边三键齐按 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一只节拍器 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 听、调、练、合 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 五个音沿着谱线往上走 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 键数和弦长都由 `piano_shapes` 按数算出。
