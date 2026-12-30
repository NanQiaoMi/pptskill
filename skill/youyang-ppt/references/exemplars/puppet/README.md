# 范例页库：`puppet`（皮影）

- **风格 DNA**：[`references/styles/puppet.md`](../../styles/puppet.md) ｜ **预设**：[`references/style-presets/puppet.json`](../../style-presets/puppet.json)
- **虚拟连贯题材**：《灯一亮，就开场：一家小剧团的头三年》（人数、场次与上座率均为虚构）。
- **核心设计示范**：一个皮影是一个角色，身量多高数就多大，灯亮了颜色才出来。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 大公鸡站在灯心里 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 武将放大到出血 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 身量就是人数 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 亮了十六盏灯 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 只有灯不一样 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 暗场里一圈灯光 | 中 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 同一张皮走四步 | 轻 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 全班人马的暗影 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 角色的身量由 `puppet_shapes.place` 按数定，量过与数一致。
