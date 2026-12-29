# 范例页库：`taper`（宽流）

- **风格 DNA**：[`references/styles/taper.md`](../../styles/taper.md) ｜ **预设**：[`references/style-presets/taper.json`](../../style-presets/taper.json)
- **虚拟连贯题材**：《一百天晨跑，31 个人到了终点》（虚构的跑步社群，数字均为虚构）。
- **核心设计示范**：全套只有一条河：封面流走的 380、370、219 人，结尾按同样的宽度汇回来。珊瑚色只表示流走的。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 三道关三种拐法，剩一条细线 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 安静的一页，只拐一次 | 轻 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 绕弯，外圈的水转不过来 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 页宽就是一千人 | 满 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 两条河同宽出发 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 掉头 | 满 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 左右交替流走 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 流走的几股汇回来 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。`stream_shapes.py measure` 量过河宽。
