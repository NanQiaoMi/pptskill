# 范例页库：`kite`（风筝）

- **风格 DNA**：[`references/styles/kite.md`](../../styles/kite.md) ｜ **预设**：[`references/style-presets/kite.json`](../../style-presets/kite.json)
- **虚拟连贯题材**：《再放一段线：新业务的第三年》（公司、城市与数字均为虚构）。
- **核心设计示范**：飞多高就是多少，一只是一个试点，全套跟着同一只沙燕。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一只沙燕，一个很小的人 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一个绕满红线的线轴 | 中 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 飞多高就是多少 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一只是一个，没成的是白纸 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 线放得短，线放得长 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一根长线，一只小风筝 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 扎、糊、绘、放 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 傍晚，收线 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 只数和高度都由 `kite_shapes` 按数算出。
