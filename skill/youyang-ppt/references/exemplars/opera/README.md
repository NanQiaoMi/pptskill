# 范例页库：`opera`（脸谱）

- **风格 DNA**：[`references/styles/opera.md`](../../styles/opera.md) ｜ **预设**：[`references/style-presets/opera.json`](../../style-presets/opera.json)
- **虚拟连贯题材**：《换到对面，再看一遍：退货新流程五个岗位怎么看》（岗位与数字均为虚构）。
- **核心设计示范**：封面一张脸两种颜色；结尾还是这张脸，左右换了颜色，旁边放着笔和颜料。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一张左半红、右半蓝的京剧脸谱 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 放大的半张绿脸谱 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五张脸谱，油彩高度从八成六到三成一 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 十二张小脸谱里前 4 张画好 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边半张没画，右边两半都画好 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 绿、红、紫三张脸谱叠着 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四张脸谱从底色画到全妆，第四张空着 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 一张蓝红脸谱，旁边是笔和颜料碗 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 油彩的高按百分数算出，满脸是 100。
