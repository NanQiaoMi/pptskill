# 范例页库：`porcelain`（青花）

- **风格 DNA**：[`references/styles/porcelain.md`](../../styles/porcelain.md) ｜ **预设**：[`references/style-presets/porcelain.json`](../../style-presets/porcelain.json)
- **虚拟连贯题材**：《柜子里的三件瓷器》（人物、年份与器物均为虚构）。
- **核心设计示范**：花纹绕着器物走，带子的高度就是数；红色只给补过的和最近的一代。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一蓝一红两条鱼 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 碎成七块，花纹还对得上 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一圈花纹是一代人 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一片水纹是一年 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同样大的两条鱼，差五十二年 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 十一枚红钉 | 满 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 同一块瓷片走四步 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 笔已经落下第一笔 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 `glaze_shapes.py scales` 数过水纹。
