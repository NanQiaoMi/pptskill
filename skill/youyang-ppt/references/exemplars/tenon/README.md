# 范例页库：`tenon`（榫卯）

- **风格 DNA**：[`references/styles/tenon.md`](../../styles/tenon.md) ｜ **预设**：[`references/style-presets/tenon.json`](../../style-presets/tenon.json)
- **虚拟连贯题材**：《九个人，怎样搭成一个组》（人数、天数与次数均为虚构）。
- **核心设计示范**：一个部件是一个角色，木头多长数就多大，朱红只涂接口。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 九件拆开，等着装 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 只放大一处接口 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一根梁分四段 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 真的有三十六根销 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一处接口比对没对上 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一张不用钉子的凳子 | 中 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 同一块木头走四步 | 轻 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 拆开的到这里装好 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 每段木头的长短由 `tenon_shapes.chain` 按数画出，正面的面积量过与数一致。
