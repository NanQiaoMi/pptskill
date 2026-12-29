# 范例页库：`zipper`（拉链）

- **风格 DNA**：[`references/styles/zipper.md`](../../styles/zipper.md) ｜ **预设**：[`references/style-presets/zipper.json`](../../style-presets/zipper.json)
- **虚拟连贯题材**：《再拉一把，就合上了：两个客服团队合并，三十项做法对齐了几项》（团队与数字均为虚构）。
- **核心设计示范**：从先对牙到拉到头，一对牙是一项做法。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 斜拉链，合上 21 对 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 两排牙的大特写 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 拉头有多高就对齐了几项 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 口子里写着 9 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 牙距不一样，对一颗咬一颗 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 里衬卡住了拉头 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 对、扣、拉、收 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 拉到头，里衬不见了 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 牙数和拉头位置都由 `zipper_shapes` 按数算出。
