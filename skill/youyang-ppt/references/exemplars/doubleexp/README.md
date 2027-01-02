# 范例页库：`doubleexp`（双重曝光）

- **风格 DNA**：[`references/styles/doubleexp.md`](../../styles/doubleexp.md) ｜ **预设**：[`references/style-presets/doubleexp.json`](../../style-presets/doubleexp.json)
- **虚拟连贯题材**：《先走一趟，再拿主意：谁去过现场》（团队与数字均为虚构）。
- **核心设计示范**：封面一个人看着左边的标题，脑子里是傍晚的山；结尾换了一片山，太阳更低。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一个侧脸里装着落日、山和松林，头顶长着松树 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 朝右的侧脸里是夜里亮着灯的城和月亮 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五个头像里的地平线一个比一个高，最后一个有太阳 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 二十六个小头像里 7 个有风景 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 两个侧脸面对面，左边装着楼，右边装着山 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一张放大的侧脸里是夜空、山和一顶亮着的帐篷 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四个头像里的山越来越多，第三个有太阳 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 一个装着低低的落日和山的侧脸 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 轮廓里的山、树和落日由 `doubleexp_shapes` 算出，都裁在轮廓里。
