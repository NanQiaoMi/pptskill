# 范例页库：`lighthouse`（灯塔）

- **风格 DNA**：[`references/styles/lighthouse.md`](../../styles/lighthouse.md) ｜ **预设**：[`references/style-presets/lighthouse.json`](../../style-presets/lighthouse.json)
- **虚拟连贯题材**：《照远一点，再开船：六处盲区的值守计划》（团队与数字均为虚构）。
- **核心设计示范**：从点灯到天亮，光照到多少就是看住了多少。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一座灯塔一道光，只照到一条船 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 透镜特写，上下出血 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 光多长，就是提前多少分钟 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 俯视一圈海，光照着七成多 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 一本日志，左页三行右页十行 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 远处一座小灯塔 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 望远镜、铜铃、马灯、书桌，一级一级往上 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 天亮了，六条船都在路上 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 角度、光长和船数都由 `lighthouse_shapes` 按数算出。
