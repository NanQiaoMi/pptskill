# 范例页库：`origami`（折纸）

- **风格 DNA**：[`references/styles/origami.md`](../../styles/origami.md) ｜ **预设**：[`references/style-presets/origami.json`](../../style-presets/origami.json)
- **虚拟连贯题材**：《还是那张纸，已经会飞了：同样的人和钱，换个折法》（项目与数字均为虚构）。
- **核心设计示范**：封面一只鹤飞在原来那张纸上；结尾一只红的带着四只白的。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 红色纸鹤飞在一张带折痕的白色方纸上方 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一张大白纸，右下角折过来是红的 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五条来回折的纸比高矮，报销那条最高、是红的 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 八团揉皱的白纸和一只红色纸鹤 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边摊开的带折痕的纸，右边折好的纸鹤 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 放大的方纸上铺满浅红的折痕 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 同一张纸一步多折一下，第三步成了红纸鹤 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 一只红色纸鹤带着四只白色小纸鹤 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 每个折面的深浅由 `origami_shapes` 按一盏灯算出。
