# 范例页库：`gacha`（扭蛋机）

- **风格 DNA**：[`references/styles/gacha.md`](../../styles/gacha.md) ｜ **预设**：[`references/style-presets/gacha.json`](../../style-presets/gacha.json)
- **虚拟连贯题材**：《别猜了，拧开看看：新一批扭蛋的二十颗抽样》（店铺与数字均为虚构）。
- **核心设计示范**：从罐里还有十九颗，到二十颗都打开摆好，一颗一直是一个。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一台扭蛋机，掉出来一颗打开了 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 旋钮特写，一圈二十格 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四根管子，一种一根 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一盘一百颗，五颗紫的 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 四罐二十颗，配比不同 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一颗没打开的扭蛋 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一条滑道走四级 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 罐子空了，二十只玩偶站好 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 颗数和堆法都由 `gacha_shapes` 按数算出，不重叠、不悬空。
