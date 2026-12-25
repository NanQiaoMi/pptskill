# 范例页库：`modular`（拼格）

- **风格 DNA**：[`references/styles/modular.md`](../../styles/modular.md) ｜ **预设**：[`references/style-presets/modular.json`](../../style-presets/modular.json)
- **虚拟连贯题材**：《一人一块》（街区灯会共建，人数和材料均为虚构）。
- **核心设计示范**：封面的鸟、大数字“22”、两张脸是同一批二十二块积木，只换了拼法。橙色只有一个意思：最后那一块。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 标题一字一格，就是鸟的身体 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 只剩一块积木，看向标题 | 轻 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 格子数就是板数，还认得出原来是什么 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 数字由二十二个人拼成 | 满 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一批积木重拼成两张脸 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 格子放大，缺一格就是缺了嘴 | 满 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一级踩着一级，步骤名压在台阶上 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 满墙只缺一处，缺口留给行动 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error；`grid_shapes.py count` 的块数与页面上写的数一致。
