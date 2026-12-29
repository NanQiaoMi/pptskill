# 范例页库：`magnet`（磁铁）

- **风格 DNA**：[`references/styles/magnet.md`](../../styles/magnet.md) ｜ **预设**：[`references/style-presets/magnet.json`](../../style-presets/magnet.json)
- **虚拟连贯题材**：《一靠近，都过来了：老客户带来 26 位新客户》（小店与数字均为虚构）。
- **核心设计示范**：从正飞过来到都挂住了，一直是同一块磁铁。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 红色马蹄形磁铁吸住一串回形针，还有几枚正飞过来 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 放大的磁铁两头各挂两枚回形针 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四根高低不同的条形磁铁，朋友介绍最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 二十六枚回形针里 19 枚是蓝的 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边散着的回形针，右边吸住回形针的磁铁 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 磁铁下面远远一枚回形针 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 吸住越来越多回形针的磁铁 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 磁铁在左边，挂满回形针 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 回形针飞的方向由 `magnet_shapes` 朝着磁铁的一头算出。
