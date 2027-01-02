# 范例页库：`disco`（迪斯科球）

- **风格 DNA**：[`references/styles/disco.md`](../../styles/disco.md) ｜ **预设**：[`references/style-presets/disco.json`](../../style-presets/disco.json)
- **虚拟连贯题材**：《灯一打，都在发光：一百个人的年会》（公司和数字均为虚构）。
- **核心设计示范**：封面一颗球把光射向四边；结尾球下面亮起跳舞的地板。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 深紫房间里一颗大镜面球，七道光 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 放大的镜面球，出血到右下 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一颗球正面一百块镜片，72 块按部门上色 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 二十颗小球里前 9 颗亮着 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边一颗暗球，右边一颗亮球 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 三盏灯，中间一束黄光落在空地上 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四盏灯亮到第三盏 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 镜面球下面一条发亮的格子地板 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 数据页的球正面正好一百块镜片，一块一个人。
