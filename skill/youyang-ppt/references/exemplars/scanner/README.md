# 范例页库：`scanner`（安检机）

- **风格 DNA**：[`references/styles/scanner.md`](../../styles/scanner.md) ｜ **预设**：[`references/style-presets/scanner.json`](../../style-presets/scanner.json)
- **虚拟连贯题材**：《不用打开，也看得清：给项目做一次自查》（项目与数字均为虚构）。
- **核心设计示范**：封面一箱东西叠得满满的，有一件没申报；结尾只剩三样，清清楚楚。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 安检机里的长箱子，十三件东西叠在一起，剪刀被红角框框住 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 机器里放大的包，电脑、耳机、钥匙和球鞋叠着 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一只长包里五件东西，长度是人数，钥匙被框住 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 三十五件小东西里三件被红角框框住 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边关着的橙色包，右边看得见里面的包 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 小熊肚子里一把钥匙被红角框框住 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 传送带上四只包，第三只看得见里面 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 一只包里清清楚楚的本子、耳机和雨伞 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 东西的长短、高矮和透明度由 `scanner_shapes` 算出。
