# 范例页库：`marble`（湖染纸）

- **风格 DNA**：[`references/styles/marble.md`](../../styles/marble.md) ｜ **预设**：[`references/style-presets/marble.json`](../../style-presets/marble.json)
- **虚拟连贯题材**：《一池颜色：旧书装帧铺的一年》（铺子、占比与天数均为虚构）。
- **核心设计示范**：颜色的面积就是占比，花纹越整齐事情理得越顺，字只写在书名签和素纸上。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 整页是一本书的封面 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一半全空一半全满 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 滴出来的面积就是占比 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 真的有十二张小样 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 同一池颜色比梳没梳 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 用针拨出三朵郁金香 | 中 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 同一池颜色走四步 | 轻 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 八本书合成一架 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 四种颜色的面积由 `marble_shapes.bloom` 滴出，量过与占比一致。
