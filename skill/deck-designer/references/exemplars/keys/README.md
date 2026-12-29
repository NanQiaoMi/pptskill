# 范例页库：`keys`（钥匙）

- **风格 DNA**：[`references/styles/keys.md`](../../styles/keys.md) ｜ **预设**：[`references/style-presets/keys.json`](../../style-presets/keys.json)
- **虚拟连贯题材**：《试到第四把，锁就开了：试了四种办法，找到一种能用的》（团队与数字均为虚构）。
- **核心设计示范**：从试到第四把到打开以后往前走，插着的那把就是管用的办法。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 打开的金锁插着第四把钥匙，旁边三把试过的 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 锁眼的特写 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四把钥匙，分批交付最长 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 二十四把里 3 把是金色 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 关着的锁和打开的锁 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 一把插不进去的绿钥匙 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一步开一把锁 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 打开的锁在左边 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 钥匙的长短由 `keys_shapes` 按数算出。
