# 范例页库：`colossus`（一物巨像）

- **风格 DNA**：[`references/styles/colossus.md`](../../styles/colossus.md) ｜ **预设**：[`references/style-presets/colossus.json`](../../style-presets/colossus.json)
- **虚拟连贯题材**：《街口煎饼摊的一年账本》（摊位、价格与占比均为虚构）。
- **核心设计示范**：整份只有一颗蛋。封面是整颗，接着磕开、切片、煎开、对半，结尾剩半个壳。全部为矢量。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 整颗蛋冲出四边，标题写在壳上 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 贴到壳上，一道裂缝 | 满 |
| 03 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 横切三层，揭开留下的那层 | 满 |
| 04 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 蛋黄面积就是占比 | 满 |
| 05 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 满屏蛋黄，一句话 | 满 |
| 06 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左煮右煎，合成一个轮廓 | 满 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 完整、裂开、见黄 | 满 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 半个壳，蛋黄升起来 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。
