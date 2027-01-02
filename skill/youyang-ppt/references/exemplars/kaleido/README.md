# 范例页库：`kaleido`（万花筒）

- **风格 DNA**：[`references/styles/kaleido.md`](../../styles/kaleido.md) ｜ **预设**：[`references/style-presets/kaleido.json`](../../style-presets/kaleido.json)
- **虚拟连贯题材**：《同一把碎片，转一下就开花：换个问法，多开出二十种答案》（访谈与数字均为虚构）。
- **核心设计示范**：封面半朵大花从页底开上来；结尾同样的碎片换了瓣数，从左边开进来。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 深紫底上一朵二十四瓣的大花从页底开上来 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一朵十六瓣的花被右下角切掉 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五朵花瓣数从 4 到 24 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 三十朵小花里 24 朵有颜色 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边一朵四瓣花，右边一朵二十四瓣花 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一把散开的彩色碎片 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一朵花分四步越开越满，第三朵有颜色 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 一朵十八瓣的花从左边开进来 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 花瓣的位置和瓣数由 `kaleido_shapes` 算出。
