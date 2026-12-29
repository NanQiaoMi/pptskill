# 范例页库：`torn`（撕海报）

- **风格 DNA**：[`references/styles/torn.md`](../../styles/torn.md) ｜ **预设**：[`references/style-presets/torn.json`](../../style-presets/torn.json)
- **虚拟连贯题材**：《都说满意，其实是将就：一次客户回访》（项目与数字均为虚构）。
- **核心设计示范**：封面撕开一道口子，看到底下的脸在难过；结尾旧海报撕光了，底下换成一张真的笑脸。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 明黄海报被横着撕开，上面是笑脸，底下是难过的脸 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 海报右半边撕掉，露出蓝底上的粉色大脸 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一百人里 62 人会再买、35 人会推荐、12 人真满意，三层开口一层套一层 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 三十六张纸片里 8 张有笑脸 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边一张笑脸海报，右边同一张被撕开 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 粉底上一条蓝色撕口，里面三张往下撇的嘴 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四张海报一步比一步撕得深 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 蓝底上一张完整的笑脸，旧海报只剩边角 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 撕口和开口的宽窄由 `torn_shapes` 算出。
