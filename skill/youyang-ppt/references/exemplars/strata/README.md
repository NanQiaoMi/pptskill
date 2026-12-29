# 范例页库：`strata`（地层）

- **风格 DNA**：[`references/styles/strata.md`](../../styles/strata.md) ｜ **预设**：[`references/style-presets/strata.json`](../../style-presets/strata.json)
- **虚拟连贯题材**：《修一个按钮，挖出八年旧账》（虚构的软件维护故事，数字均为虚构）。
- **核心设计示范**：整套是同一片地面以下：第 3 页的坑底就是第 6 页的井口，层面坡度全套一样。青绿一页只有一处。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一年一样厚，旧东西埋在它那一年 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 只有一口看不到底的井 | 轻 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 台阶多厚就是多少小时，梯子可以数 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 四十七条土芯，只有三条有来历 | 满 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 两口井同一条地面线 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 接着上一页往下，一束光里写结论 | 满 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四条坑道，走完才到 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 往坑里放一封信 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。`layer_shapes.py depth` 核对过层厚和井深。
