# 范例页库：`owl`（猫头鹰）

- **风格 DNA**：[`references/styles/owl.md`](../../styles/owl.md) ｜ **预设**：[`references/style-presets/owl.json`](../../style-presets/owl.json)
- **虚拟连贯题材**：《都睡了，它还醒着：一个园区的夜班》（项目与数字均为虚构）。
- **核心设计示范**：从半夜到天亮，一直是同一只猫头鹰守着同一排房子。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 墨绿夜空，一只猫头鹰睁着眼站在大月亮前的树枝上，下面的房子都黑着 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 放大的猫头鹰脸，一双黄色大眼 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四根木桩，凌晨三点最高，上面的猫头鹰醒着 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 二十六只猫头鹰里 24 只睁着眼 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边睡着，右边睁着眼站在月亮前 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一排黑着的房子，右上一只小猫头鹰 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 月亮走过树枝，走到第三步变圆 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 太阳升起来，猫头鹰还站在树枝上 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 木桩的高矮由 `owl_shapes` 按数算出。
