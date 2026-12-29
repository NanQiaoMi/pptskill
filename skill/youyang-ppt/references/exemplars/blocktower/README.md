# 范例页库：`blocktower`（叠叠木）

- **风格 DNA**：[`references/styles/blocktower.md`](../../styles/blocktower.md) ｜ **预设**：[`references/style-presets/blocktower.json`](../../style-presets/blocktower.json)
- **虚拟连贯题材**：《抽掉四根，还站得住：三十六道审批的精简》（公司与数字均为虚构）。
- **核心设计示范**：从整座三十六根到空出四处，一根是一道流程。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 塔空四处，四根在旁 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 塔身特写，还没动手 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四座塔，高低不同 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 四个洞，换来三天 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 整座和空四处并排 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 只有一根朱红木块 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一步少一根 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 塔在左，四根在桌上 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 塔高和空洞都由 `blocks_shapes` 按数算出。
