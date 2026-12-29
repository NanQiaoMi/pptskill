# 范例页库：`neon`（霓虹）

- **风格 DNA**：[`references/styles/neon.md`](../../styles/neon.md) ｜ **预设**：[`references/style-presets/neon.json`](../../style-presets/neon.json)
- **虚拟连贯题材**：《灯还亮着：一条夜宵街的第二年》（人数、小时数与招牌数均为虚构）。
- **核心设计示范**：亮着的灯管多长数就多大，没做到的是灰玻璃管，墙被灯照亮多少按远近算。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 外框亮了四分之三的面碗招牌 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 出血的弯管特写 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 竖管亮多少就是来了多少人 | 满 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一块招牌是一个 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一条鱼，亮三小时和七小时 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 只有一根管和一条电线 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一根管走完一整夜 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 天亮，灯关了 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 灯管的长度由 `neon_shapes` 按数算出，`tests/test_neon.py` 从图上量回来核对。
