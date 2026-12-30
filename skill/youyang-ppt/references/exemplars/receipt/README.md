# 范例页库：`receipt`（小票）

- **风格 DNA**：[`references/styles/receipt.md`](../../styles/receipt.md) ｜ **预设**：[`references/style-presets/receipt.json`](../../style-presets/receipt.json)
- **虚拟连贯题材**：《上班一年，半年在开会：一张年度工时小票》（项目与数字均为虚构）。
- **核心设计示范**：封面一张票长得顶天立地；结尾那张短短的，合计少了三分之二。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 翠绿台面上一张放大的收银小票，写着上班一年 2,080、半年在开会 1,040 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一张小票上一条很大的条形码 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五张小票从页顶垂下来，差旅那张最长 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 五十二张小票，前 26 张是白的 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边一张十一行的长票，右边一张四行的短票 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一张长到叠了七折的小票 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四个出票口，票越打越长，第三张是白的 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 一张短小票，合计 338 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 票的长短由 `receipt_shapes` 算出，各项加起来等于合计（脚本里核对过）。
