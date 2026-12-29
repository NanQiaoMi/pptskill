# 范例页库：`dotlink`（连线画）

- **风格 DNA**：[`references/styles/dotlink.md`](../../styles/dotlink.md) ｜ **预设**：[`references/style-presets/dotlink.json`](../../style-presets/dotlink.json)
- **虚拟连贯题材**：《才连一半，你已猜到了：小程序上线》（项目与数字均为虚构）。
- **核心设计示范**：封面大象连到第 31 个点；结尾 62 个点全连上，白象站在深蓝底上。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 带号码的点围成一头大象，前一半用蓝线连上，标题写在肚子里 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 放大的第 1 个点是红的，蓝线连到第 2 个 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五枚火箭各连到第几步，最后一枚涂红发射 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 十二颗星里七颗连成了，五颗还是点 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边十六个黑点，右边同样的点连成一条帆船 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一只灯泡只差底下一段，那段是红的 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 同一条船一步比一步完整，第三步涂上黄色 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 深蓝底上一头连完的白象 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 点的顺序、号码和连到第几个由 `dotlink_shapes` 算出。
