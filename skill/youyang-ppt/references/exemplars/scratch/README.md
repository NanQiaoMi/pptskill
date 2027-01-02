# 范例页库：`scratch`（刮画）

- **风格 DNA**：[`references/styles/scratch.md`](../../styles/scratch.md) ｜ **预设**：[`references/style-presets/scratch.json`](../../style-presets/scratch.json)
- **虚拟连贯题材**：《刮开表面，底下有料：换四种问法》（访谈与数字均为虚构）。
- **核心设计示范**：封面刮出一整头狮子；结尾一枚硬币刚刮开一片，等着下周三再刮一层。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 黑底上刮出一头彩色鬃毛的狮子 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 黑底上一朵彩色的大烟花 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四堆横着的彩色刮痕比高矮，跟着干一天有 34 道 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 三十块圆形刮痕里 3 块有颜色 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边一团灰刮痕，右边一朵彩色烟花 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 黑底上刮出一条彩色大鱼 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四个圆窗，刮开的部分越来越多，第三个是彩色的 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 一枚硬币刮出一片斜着的彩色痕迹 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 每道刮痕的长短由 `scratch_shapes` 算出，数据页一道就是一条。
