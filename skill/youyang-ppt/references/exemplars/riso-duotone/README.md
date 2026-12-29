# 范例页库：`riso-duotone`（孔版双色）

- **风格 DNA**：[`references/styles/riso-duotone.md`](../../styles/riso-duotone.md) ｜ **预设**：[`references/style-presets/riso-duotone.json`](../../style-presets/riso-duotone.json)
- **虚拟连贯题材**：《两个人，一本书：青禾里第三届换书节》（社区、人物与数据均为虚构）。600 本带来，490 本换成。
- **核心设计示范**：蓝色是带书来的人，红色是下一位读者，两种墨叠在一起的深色就是“换成了”。八页都用这一套含义，全部为矢量。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一实一网，相遇处变深 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一排里只有一处不同 | 满 |
| 03 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 重叠的那一行就是观点 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 圆的个数就是数字 | 中 |
| 05 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 重叠长度 = 两组共有的部分 | 轻 |
| 06 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一本书，只差有没有人 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 同一形状由蓝变红 | 轻 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 封面里的人，空出来给观众 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。
