# `cn-launch-stage` 范例库（星衡 X3 全域车载智能平台）

> **虚构演示题材**：`星衡 X3` — 新一代全域车载智能计算平台 2026 秋季旗舰发布会（8 页体育馆主屏级迷你 deck，示例数据仅作展示用途）。
> **风格 DNA**：[cn-launch-stage.md](../../styles/cn-launch-stage.md) ｜ 预设：[cn-launch-stage.json](../../style-presets/cn-launch-stage.json)

## 整套节奏与舞台设计

本套 8 页范例全程锚定深邃曜石暗场（`#07090F`）、钨丝白（`#F8FAFC`）与单一受控极光青（`#22D3EE`）舞台光束，形成完整的体育馆旗舰发布会起承转合：**中心对称车头揭幕（封面）→ 左对齐章节大字报（章节）→ 白青双行居中宣言（宣言）→ 144px 算力超级数字冲击（KPI）→ 左硬核规格 + 右 M8 3D 芯片透明抠图（分栏）→ 4.2× 倍数先行 + 厚重渐变对比柱（数据）→ 暗场灰青强反差双柱对照（前后对比）→ 左重黑收尾 + 右 M8 3D 光学环透明抠图（收尾）**。全程零卡片墙、零药丸标签、零彩虹霓虹、零白底硬贴图。

## 范例页索引与视觉评审分数

| 原型（Archetype） | 文件 | 构图母题 / 教学要点 | 视觉评审均分（最低维） |
|---|---|---|---:|
| `cover-hero` | [cover-hero.svg](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 中心对称揭幕封面：96px 重黑主标 + 地平线青光带 + 暗场车头实拍 | **5.00** (min 5) |
| `section-break` | [section-break.svg](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 地平线：标题站在一条亮线上，后面是 560px 的暗色章节号，光从线下漫开。 | M20 重做，未重评 |
| `statement` | [statement.svg](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 两行 152px：第二行用强调色，光晕压在画面下方。 | M20 重做，未重评 |
| `big-kpi` | [big-kpi.svg](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 一千零二十四个点：340px 的数字下面铺满 64 × 16 个点，正好 1024 个。 | M20 重做，未重评 |
| `split-media` | [split-media.svg](split-media.svg) · [PNG](split-media.png) · [说明](split-media.md) | 左文右 M8 3D 透明抠图：自研 SoC 芯片悬浮舞台 + 径向地光漫反射 | **5.00** (min 5) |
| `data-spotlight` | [data-spotlight.svg](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 一根光柱盖过两块灰：柱高按数值等比，只有新品用渐变，数字站在柱顶，倍数 250px 放在左侧。 | M20 重做，未重评 |
| `before-after` | [before-after.svg](before-after.svg) · [PNG](before-after.png) · [说明](before-after.md) | 四块板子和一颗芯：左边四块板用线来回连着，右边只有一颗发亮的芯片，数字在正下方对齐。 | M20 重做，未重评 |
| `closing-cta` | [closing-cta.svg](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 旗舰闭幕：76px 重黑主张 + 青色行动链接 + 右侧 M8 3D 光学环抠图 | **5.00** (min 5) |
| `process-flow` | [process-flow.svg](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 四段接力：四个箭头的长度按毫秒等比，颜色从深蓝走到亮青，合计写在标题里。 | M20 新增，未评 |

- **整套视觉评审均分**：**4.94 / 5.00**（8/8 通过，任意维度 ≥ 4，详见 `work/cn-launch-stage-ex/validation/visual_review.md`）。
- **自动化检查**：`deck_lint.py` 0 error / 0 warning；`engine.py quality-check --stage final` 0 blocking error。
- **配图资产**（均位于 `images/`，1 张暗场实拍 JPEG + 2 枚 M8 原生透明通道 RGBA PNG，合计 582.9 KB，单张均 ≤ 300 KB）：`xingheng-cover.jpg` (36.8 KB)、`xingheng-chip-cutout.png` (270.0 KB, 560×419 RGBA)、`xingheng-ring-cutout.png` (276.2 KB, 500×493 RGBA)。

## 构图变体（M13 PR K）

同一原型的另一种摆法，文件名为 `<原型>--<构图>`（默认构图不带后缀）。分镜写了 `composition` 时，画页规范和视觉评审会优先取对应的这一张。

| 原型 | 构图 | 文件 | 教学要点 |
|---|---|---|---|
| `three-pillar` | `columns` | [SVG](three-pillar.svg) · [PNG](three-pillar.png) · [说明](three-pillar.md) | 三栏并列：点阵、环形、双环三个图形领读 |
| `two-column-compare` | `versus` | [SVG](two-column-compare--versus.svg) · [PNG](two-column-compare--versus.png) · [说明](two-column-compare--versus.md) | 两半对撞：灰蓝与极光青各占半屏 |
| `big-kpi` | `right-number` | [SVG](big-kpi--right-number.svg) · [PNG](big-kpi--right-number.png) · [说明](big-kpi--right-number.md) | 左注右数：300px 巨数靠右 + 功耗色条 |
| `closing-cta` | `action-band` | [SVG](closing-cta--action-band.svg) · [PNG](closing-cta--action-band.png) · [说明](closing-cta--action-band.md) | 底部行动带：青色出血色带承载行动 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。上文的八维评分只覆盖最初的 8 页，不含这 4 页。

## M20 重做

`big-kpi`、`data-spotlight`、`before-after`、`section-break`、`statement`、`process-flow` 这几页在 M20 重画：主角放大、数据按比例画进画面、页脚小字从 16px 提到 18px。八维评分是重做前的，重做的页没有重新打分，所以已从表里去掉。
