# 范例页库：`ants`（蚂蚁）

- **风格 DNA**：[`references/styles/ants.md`](../../styles/ants.md) ｜ **预设**：[`references/style-presets/ants.json`](../../style-presets/ants.json)
- **虚拟连贯题材**：《一只一点，搬走一整块：九个人三天搬完一千二百箱》（项目与数字均为虚构）。
- **核心设计示范**：从抬起一整块到走回家门口，一直是同一队蚂蚁。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 暖橙底上，四只蚂蚁抬着叶子上的大饼干，前后五只各举一小块 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 放大的蚂蚁举着一块碎饼干 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 三只蚂蚁举着三摞，第三天最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 四十只举着碎饼干的蚂蚁 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边一整块饼干没动，右边四只各搬一小块 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 九只蚂蚁排成一队 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一路四步，前三步举起来了，尽头是蚁窝 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 两只蚂蚁举着饼干走到蚁窝门口 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 蚂蚁举着的东西由 `ants_shapes` 按手的高度摆放。
