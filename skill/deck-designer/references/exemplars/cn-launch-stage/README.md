# `cn-launch-stage` 范例库（星衡 X3 全域车载智能平台）

> **虚构演示题材**：`星衡 X3` — 新一代全域车载智能计算平台 2026 秋季旗舰发布会（8 页体育馆主屏级迷你 deck，示例数据仅作展示用途）。
> **风格 DNA**：[cn-launch-stage.md](../../styles/cn-launch-stage.md) ｜ 预设：[cn-launch-stage.json](../../style-presets/cn-launch-stage.json)

## 整套节奏与舞台设计

本套 8 页范例全程锚定深邃曜石暗场（`#07090F`）、钨丝白（`#F8FAFC`）与单一受控极光青（`#22D3EE`）舞台光束，形成完整的体育馆旗舰发布会起承转合：**中心对称车头揭幕（封面）→ 左对齐章节大字报（章节）→ 白青双行居中宣言（宣言）→ 144px 算力超级数字冲击（KPI）→ 左硬核规格 + 右 M8 3D 芯片透明抠图（分栏）→ 4.2× 倍数先行 + 厚重渐变对比柱（数据）→ 暗场灰青强反差双柱对照（前后对比）→ 左重黑收尾 + 右 M8 3D 光学环透明抠图（收尾）**。全程零卡片墙、零药丸标签、零彩虹霓虹、零白底硬贴图。

## 范例页索引与视觉评审分数

| 原型（Archetype） | 文件 | 构图母题 / 教学要点 | 视觉评审均分（最低维） |
|---|---|---|---:|
| `cover-hero` | [cover-hero.svg](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 中心对称揭幕封面：96px 重黑主标 + 地平线青光带 + 暗场车头实拍 | **5.00** (min 5) |
| `section-break` | [section-break.svg](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 章节大字报：240px 低透明底纹 `02` + 96px 超重黑章节名 + 短光束 | **4.88** (min 4) |
| `statement` | [statement.svg](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 中心轴宣言：88px 白青双行重黑大字 + 渐隐水平光带 | **4.88** (min 4) |
| `big-kpi` | [big-kpi.svg](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 144px 震撼数字冲击：`1024 TOPS` + 径向聚光 + 无框双项硬核辅证 | **4.88** (min 4) |
| `split-media` | [split-media.svg](split-media.svg) · [PNG](split-media.png) · [说明](split-media.md) | 左文右 M8 3D 透明抠图：自研 SoC 芯片悬浮舞台 + 径向地光漫反射 | **5.00** (min 5) |
| `data-spotlight` | [data-spotlight.svg](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 136px 领先倍数先行 + 3 条 32px 厚重渐变对比柱（数学精确 4.2×） | **5.00** (min 5) |
| `before-after` | [before-after.svg](before-after.svg) · [PNG](before-after.png) · [说明](before-after.md) | 暗场双柱强对比舞台：左低亮灰调 `68 ms` vs 右极光青 `11.8 ms` | **4.88** (min 4) |
| `closing-cta` | [closing-cta.svg](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 旗舰闭幕：76px 重黑主张 + 青色行动链接 + 右侧 M8 3D 光学环抠图 | **5.00** (min 5) |

- **整套视觉评审均分**：**4.94 / 5.00**（8/8 通过，任意维度 ≥ 4，详见 `work/cn-launch-stage-ex/validation/visual_review.md`）。
- **自动化检查**：`deck_lint.py` 0 error / 0 warning；`engine.py quality-check --stage final` 0 blocking error。
- **配图资产**（均位于 `images/`，1 张暗场实拍 JPEG + 2 枚 M8 原生透明通道 RGBA PNG，合计 582.9 KB，单张均 ≤ 300 KB）：`xingheng-cover.jpg` (36.8 KB)、`xingheng-chip-cutout.png` (270.0 KB, 560×419 RGBA)、`xingheng-ring-cutout.png` (276.2 KB, 500×493 RGBA)。
