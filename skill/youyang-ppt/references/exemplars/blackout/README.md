# 范例页库：`blackout`（涂黑）

- **风格 DNA**：[`references/styles/blackout.md`](../../styles/blackout.md) ｜ **预设**：[`references/style-presets/blackout.json`](../../style-presets/blackout.json)
- **虚拟连贯题材**：《删掉九成，剩下的才是重点：五份材料 6100 字》（字数与材料均为虚构）。
- **核心设计示范**：封面整页涂黑只空出一句话；结尾右边一栏黑里空着一行黄，等着写那句话。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一整页字被涂黑，只留下删掉九成、剩下的、才是重点三处大字 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 放大的黑块中间空出标题 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五条涂黑的字比长短，每条开头一小段是黄的 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 四十页稿纸里前 3 页是黄的 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边六行都在的稿纸，右边只剩两行黄的 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 八行涂黑的字压着一句话 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四张稿纸，第三张划得只剩三行黄的 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 右边一栏涂黑的字，中间空着一行黄 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 黑块的长短和边缘由 `blackout_shapes` 算出，五份材料的字数在脚本里核对过总数。
