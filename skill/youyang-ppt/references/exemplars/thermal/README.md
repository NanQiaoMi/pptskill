# 范例页库：`thermal`（热成像）

- **风格 DNA**：[`references/styles/thermal.md`](../../styles/thermal.md) ｜ **预设**：[`references/style-presets/thermal.json`](../../style-presets/thermal.json)
- **虚拟连贯题材**：《手拿开了，余温还在：一场活动散场以后》（项目与数字均为虚构）。
- **核心设计示范**：封面两只手拿开了，余温慢慢退；结尾两只手又碰到一起，指尖最热。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 深紫的墙上两只手印，左边还热，右边快凉了 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一只放大的手，指尖和掌根最热 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 网页热图，退货说明那块最大最亮 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 三十六处热斑里 28 处还是热的 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边一只凉透的杯子，右边一只烫手的杯子 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一串光脚印从左到右越来越热 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四处热斑一处比一处热，第四处还没热 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 两只手的指尖碰到一起 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 热斑的面积由 `thermal_shapes` 算出。
