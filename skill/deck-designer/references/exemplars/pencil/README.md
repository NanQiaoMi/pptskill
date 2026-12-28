# 范例页库：`pencil`（铅笔）

- **风格 DNA**：[`references/styles/pencil.md`](../../styles/pencil.md) ｜ **预设**：[`references/style-presets/pencil.json`](../../style-presets/pencil.json)
- **虚拟连贯题材**：《省着点削，还剩半截：市场部全年两百万，上半年用到哪儿了》（部门与数字均为虚构）。
- **核心设计示范**：从先削尖到画成线，一支笔是一笔钱。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 斜铅笔，刨花占着用掉的一半 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 笔尖特写，正要画 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 剩多长就是还剩几成 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一支笔压在原来的轮廓上 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 九圈对五圈 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 短笔套着延长杆 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 挑、削、画、收 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 刨花变成一条线 | 中 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 长度、圈数和刻度都由 `pencil_shapes` 按数算出。
