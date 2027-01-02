# 范例页库：`tarot`（塔罗牌）

- **风格 DNA**：[`references/styles/tarot.md`](../../styles/tarot.md) ｜ **预设**：[`references/style-presets/tarot.json`](../../style-presets/tarot.json)
- **虚拟连贯题材**：《明年的牌，先翻这张：五件事各有几成把握》（计划与数字均为虚构）。
- **核心设计示范**：封面在一叠牌里翻开太阳；结尾月亮和太阳叠在一起，等三月重新洗牌。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一叠蓝色牌背上翻开一张有脸的太阳 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一弯闭着眼的月亮 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五张太阳牌，亮的光从九道到两道 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 十张小牌里前 7 张翻开 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边五张扣着的牌，右边一张翻开的星星 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一张高塔牌出血到页边 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四张牌翻到第三张太阳 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 月亮牌和太阳牌叠在一起 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 牌面图案和歪斜由 `tarot_shapes` 算出，太阳亮几道光按把握数画。
