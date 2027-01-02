# 范例页库：`rocket`（火箭）

- **风格 DNA**：[`references/styles/rocket.md`](../../styles/rocket.md) ｜ **预设**：[`references/style-presets/rocket.json`](../../style-presets/rocket.json)
- **虚拟连贯题材**：《甩掉两级，才上得去：一款记账应用的五次发布》（应用和数字均为虚构）。
- **核心设计示范**：封面火箭已经飞起来；结尾回到地面，是还没按下去的那个红按钮。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 一枚米白火箭往右上飞，左下两节空箭体 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 一枚刚点火的火箭和塔架 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 五枚火箭飞到不同高度，六月最高 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 十枚小火箭里前 3 枚点着火 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 左边火箭背着两节没动，右边一级飞起来 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 月面上一面小红旗，远处一颗小地球 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四颗星球，火箭停在第三颗 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 控制台上一个大红按钮 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 数据页从地面量到箭头，高度按收入算。
