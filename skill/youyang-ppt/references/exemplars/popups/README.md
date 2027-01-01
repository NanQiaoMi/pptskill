# 范例页库：`popups`（老电脑弹窗）

- **风格 DNA**：[`references/styles/popups.md`](../../styles/popups.md) ｜ **预设**：[`references/style-presets/popups.json`](../../style-presets/popups.json)
- **虚拟连贯题材**：《先关掉这 37 个窗口：一天被打断 41 次》（记录与数字均为虚构）。
- **核心设计示范**：封面三十六个窗口一路弹下来；结尾桌面上只剩一个，写着做完了。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 老电脑桌面上一串窗口弹下来，最前面的窗口写着先关掉这 37 个窗口 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一个带黄色感叹号的大窗口 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五摞窗口比高矮，群消息 21 个最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 六十个小窗口里前 23 个是亮的 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边一串窗口，右边一个进度条走到八成的窗口 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一支箭头停在一个大窗口边上 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四个窗口的进度条一个比一个满，第三个是亮的 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 只剩一个窗口，进度条满了 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 窗口弹落的位置由 `popups_shapes` 算出。
