# 范例页库：`typescale`（字号）

- **风格 DNA**：[`references/styles/typescale.md`](../../styles/typescale.md) ｜ **预设**：[`references/style-presets/typescale.json`](../../style-presets/typescale.json)
- **虚拟连贯题材**：《一场周会里谁在说话》（分钟数均为虚构）。
- **核心设计示范**：没有任何图形，字号就是数值。八页八种排布：越说越小的一行、只有一行小字的安静页、一个大的带一列小的、同一个词写两遍、转 90 度压页边、大字里住小字、斜着下楼梯、字墙。黄色只有一个意思：一直在听的那个人。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 每个字是前一个的一半，越说越小 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 整页只有一行小字 | 轻 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 字号就是发言的分钟数 | 满 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 同一个词写两遍，一大一小 | 满 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 两个词各压一条页边，转 90 度 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 大字的空处住着小字 | 满 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 3、2、1 斜着下楼梯 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 几行字拼成一面墙 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`，按本风格 `lint_overrides` 的放宽值）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。所有字导出后都是可编辑文本框。
