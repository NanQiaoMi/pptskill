# 范例页库：`snail`（蜗牛）

- **风格 DNA**：[`references/styles/snail.md`](../../styles/snail.md) ｜ **预设**：[`references/style-presets/snail.json`](../../style-presets/snail.json)
- **虚拟连贯题材**：《慢一点，一直在走：十二公里的路走完八公里》（项目与数字均为虚构）。
- **核心设计示范**：从走到第 8 格到小旗就在前面，一直是同一只蜗牛。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 浅紫底上，一只橘红壳的蜗牛爬到第 8 格 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 放大的蜗牛 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四只往上爬的蜗牛，四月最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 三十只蜗牛里 26 只露着头 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边缩在壳里，右边往前爬 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 月亮下一只小蜗牛，身后一道长长的亮痕 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一根树枝上走四步，蜗牛在第三步 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 蜗牛在左边，前面就是小旗 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 蜗牛的鼻尖由 `snail_shapes` 按一格的宽算出。
