# 范例页库：`coaster`（过山车）

- **风格 DNA**：[`references/styles/coaster.md`](../../styles/coaster.md) ｜ **预设**：[`references/style-presets/coaster.json`](../../style-presets/coaster.json)
- **虚拟连贯题材**：《冲下去，才翻得上来：一家海边旅馆的十二个月》（旅馆和收入均为虚构）。
- **核心设计示范**：封面车正冲过最高点；结尾车停在站台里，等下一趟。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 红色过山车冲过最高点，四节车的人举着手 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 三节小车沿轨道往右上爬 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 十二座架子上的轨道，六月最低十一月最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 十二节小车，前 8 节坐着人 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边一条平轨，右边一条起伏的轨道 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 过山车的大圆圈，三节车在圈顶头朝下 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四个坡，小车停在第三个坡顶 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 红白棚子的站台里停着四节车 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 数据页的轨道按每月收入算高，最高和最低处都是平的。
