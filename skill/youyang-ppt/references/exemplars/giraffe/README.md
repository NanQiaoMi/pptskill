# 范例页库：`giraffe`（长颈鹿）

- **风格 DNA**：[`references/styles/giraffe.md`](../../styles/giraffe.md) ｜ **预设**：[`references/style-presets/giraffe.json`](../../style-presets/giraffe.json)
- **虚拟连贯题材**：《半年时间，长高一截：营收从 320 万到 410 万》（公司与数字均为虚构）。
- **核心设计示范**：从半年长高一截到明年再来量一次，尺子一直是同一把。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 长颈鹿站在尺子旁，头顶在 4.1，旧记号在 3.2 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 头顶和刻度的特写 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 树篱后面四只长颈鹿，城东最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 二十四只小鸟里 16 只是蓝的 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 一月矮、六月高的长颈鹿 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 长颈鹿够着树叶 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一步比一步高的长颈鹿 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 尺子和长颈鹿在左边 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 头顶、横杆和刻度由 `giraffe_shapes` 按同一把尺算出。
