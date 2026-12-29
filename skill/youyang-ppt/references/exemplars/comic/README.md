# 范例页库：`comic`（漫画分镜）

- **风格 DNA**：[`references/styles/comic.md`](../../styles/comic.md) ｜ **预设**：[`references/style-presets/comic.json`](../../style-presets/comic.json)
- **虚拟连贯题材**：《早高峰的四十秒》（咖啡店、秒数与号码均为虚构）。
- **核心设计示范**：一次服务流程复盘。格子的大小就是时间，空出来的就是省下的；手、杯子和人影都是原创造型，全部为矢量。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 杯盖冲出格子，钟面转过四十秒 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一条胶片里只歪一格 | 满 |
| 03 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一样的杯子，停住的手指 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 四十格就是四十秒 | 中 |
| 05 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 格子面积等于秒数，窄了就换行 | 中 |
| 06 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 两条同比例的胶片，空出来的就是省下的 | 中 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 三格不一样大，杯子跨过格缝 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 和封面对调，杯子上多了号码 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。
