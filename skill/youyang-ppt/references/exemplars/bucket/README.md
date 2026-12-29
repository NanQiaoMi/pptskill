# 范例页库：`bucket`（木桶）

- **风格 DNA**：[`references/styles/bucket.md`](../../styles/bucket.md) ｜ **预设**：[`references/style-presets/bucket.json`](../../style-presets/bucket.json)
- **虚拟连贯题材**：《哪块最短，先补哪块：七个环节，卡在交付这一环》（公司与数字均为虚构）。
- **核心设计示范**：从缺口漏水到补齐装满，水面永远等于最短的那块板。

| # | 原型 ID | 文件 | 教学要点 | 浓度 |
|---|---|---|---|---|
| 01 | `cover-hero` | [SVG](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 短了一块板的木桶，水从红板上流下 | 满 |
| 02 | `section-break` | [SVG](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 缺口的特写 | 满 |
| 03 | `data-spotlight` | [SVG](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 四块木板，交付最短 | 中 |
| 04 | `big-kpi` | [SVG](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 二十四只桶里 17 只装满 | 中 |
| 05 | `two-column-compare` | [SVG](two-column-compare.svg) · [PNG](two-column-compare.png) · [说明](two-column-compare.md) | 漏水的桶和装满的桶 | 中 |
| 06 | `statement` | [SVG](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 五滴水 | 轻 |
| 07 | `process-flow` | [SVG](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 一步补高一截 | 中 |
| 08 | `closing-cta` | [SVG](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 补齐装满的木桶 | 满 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。 水面高度由 `bucket_shapes` 按最短的板算出。
