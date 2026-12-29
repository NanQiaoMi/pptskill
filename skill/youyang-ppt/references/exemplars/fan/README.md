# 范例页库：`fan`（折扇）

- **风格 DNA**：[`references/styles/fan.md`](../../styles/fan.md) ｜ **预设**：[`references/style-presets/fan.json`](../../style-presets/fan.json)
- **虚拟连贯题材**：《慢慢展开：一门老手艺的新生意》（扇子铺、销量与工序数均为虚构）。
- **核心设计示范**：扇子打开多大就是卖了多少，一折是一道工序、一个月。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 画满的扇子，空着的纸 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 走到折痕跟前 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 打开多大就是卖了多少 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一折是一道工序 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 一样的扇子，开得不一样 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 合上的一把 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 从一张纸到一把扇 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 开成一轮满月 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 打开的角度和折数都由 `fan_shapes` 按数算出。
