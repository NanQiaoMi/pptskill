# 范例页库：`balloon`（热气球）

- **风格 DNA**：[`references/styles/balloon.md`](../../styles/balloon.md) ｜ **预设**：[`references/style-presets/balloon.json`](../../style-presets/balloon.json)
- **虚拟连贯题材**：《扔掉一袋，又高一截：六件老事的年底盘点》（公司与数字均为虚构）。
- **核心设计示范**：从六袋都挂着到扔掉三袋，一袋是一件老事。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 扔了三袋，升高三节 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 藤篮特写，六袋都在 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五只气球，高低不同 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 三节绳，三只沙袋 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 一只在地，一只升空 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一只红沙袋往下掉 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一步一袋，越扔越高 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 气球升着，三袋落地 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 高度都由 `balloon_shapes` 按扔掉的袋数算出。
