# 范例页库：`jigsaw`（拼图）

- **风格 DNA**：[`references/styles/jigsaw.md`](../../styles/jigsaw.md) ｜ **预设**：[`references/style-presets/jigsaw.json`](../../style-presets/jigsaw.json)
- **虚拟连贯题材**：《只差一块，就拼完了：二十项准备，做完十九项》（活动与数字均为虚构）。
- **核心设计示范**：从空着一块到拼完挂起来，空着几块就是还差几项。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 缺一块的帆船拼图，那块放在旁边 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 空位的特写 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四摞拼图块，会场最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 二十格里空着一格 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 散开的六块和拼好的一幅 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 两块正要咬上 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一步多拼一块 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 拼完的帆船画 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 每块的形状由 `jigsaw_shapes` 按相邻两格同一条线切出，拼得上。
