# 范例页库：`exploded`（爆炸图）

- **风格 DNA**：[`references/styles/exploded.md`](../../styles/exploded.md) ｜ **预设**：[`references/style-presets/exploded.json`](../../style-presets/exploded.json)
- **虚拟连贯题材**：《拆开看，贵在哪一层：一个 38 元的汉堡》（账目与数字均为虚构）。
- **核心设计示范**：封面六层沿斜轴拆开；中间合上一次；结尾刚掀开一条缝，等着再拆一遍。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一个汉堡沿斜轴拆成六层 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一个合上的大汉堡，头上露出一截虚线 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五层圆饼比厚薄，房租 12 元最厚 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 三十八个小汉堡里 3 个有颜色 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边拆开六层的汉堡，右边合上四层的汉堡 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一个占满右半页的大汉堡 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四个盘子上的汉堡越叠越高，第三个有颜色 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 三层竖着拆开的汉堡 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 每层的厚薄和位置由 `exploded_shapes` 算出，五项加起来正好 38 元（脚本里核对过）。
