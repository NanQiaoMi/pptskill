# `keynote-apple` 范例库（Lumen S1 全光谱桌面阅读灯）

> **虚构演示题材**：`Lumen S1` — 一款极简航空铝全光谱桌面阅读灯的 2026 春季发布会（8 页完整起承转合迷你 deck，示例数据仅作展示用途）。
> **风格 DNA**：[keynote-apple.md](../../styles/keynote-apple.md) ｜ 预设：[keynote-apple.json](../../style-presets/keynote-apple.json)

## 整套节奏与呼吸设计

本套 8 页范例构成完整的画廊级发布会叙事节奏：**右图定调（封面）→ 极简章停（章节）→ 唯一深黑反转情绪峰值（宣言，1/8 = 12.5% ≤ 25% 豁免上限）→ 左巨数右微距（KPI）→ 左图右文工艺反转（分栏）→ 极简 3 条直标对比（数据）→ 无卡片发丝线对照（前后对比）→ 居中静谧闭幕（收尾）**。全程零文字卡片、零药丸标签、零进度条装饰、零全大写英文眉题。

## 范例页索引与视觉评审分数

| 原型（Archetype） | 文件 | 构图母题 / 教学要点 | 视觉评审均分（最低维） |
|---|---|---|---:|
| `cover-hero` | [cover-hero.svg](cover-hero.svg) · [PNG](cover-hero.png) · [说明](cover-hero.md) | 左 5 栏 88px 巨字 + 右 7 栏定向羽化产品摄影满幅出血 | **5.00** (min 5) |
| `section-break` | [section-break.svg](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 72px 蓝章号 + 96px 章节名 + 右半屏 65%+ 建筑感留白 | **4.88** (min 4) |
| `statement` | [statement.svg](statement.svg) · [PNG](statement.png) · [说明](statement.md) | 深黑舞台豁免（`#0B0B0D`）+ 92px 居中两行诗意宣言 | **4.88** (min 4) |
| `big-kpi` | [big-kpi.svg](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 136px 强调蓝巨数 + 基线齐平单位 + 右侧光学微距出血 | **4.88** (min 4) |
| `split-media` | [split-media.svg](split-media.svg) · [PNG](split-media.png) · [说明](split-media.md) | 左图右文镜像反转：CNC 铝转轴满幅出血 + 右栏无框规格 | **5.00** (min 5) |
| `data-spotlight` | [data-spotlight.svg](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 128px 巨型倍数 + 3 条双色直接标注水平柱（无网格无图例） | **5.00** (min 5) |
| `before-after` | [before-after.svg](before-after.svg) · [PNG](before-after.png) · [说明](before-after.md) | 去卡片化双栏对照：1px 发丝线 + 灰黑明度差 + 底部高亮结论 | **4.62** (min 4) |
| `closing-cta` | [closing-cta.svg](closing-cta.svg) · [PNG](closing-cta.png) · [说明](closing-cta.md) | 居中画廊闭幕：84px 主标 + 苹果式蓝字链接（非胶囊按钮） | **4.88** (min 4) |

- **整套视觉评审均分**：**4.89 / 5.00**（8/8 通过，任意维度 ≥ 4，详见 `work/keynote-apple-ex/validation/visual_review.md`）。
- **自动化检查**：`deck_lint.py` 0 error / 0 warning；`engine.py quality-check --stage final` 0 blocking error。
- **配图资产**（均位于 `images/`，定向羽化并压缩为 JPEG q=85，合计 63.3 KB）：`lumen-hero.jpg` (10.6 KB)、`lumen-optics.jpg` (25.6 KB)、`lumen-craft.jpg` (27.0 KB)。

## 构图变体（M13 PR K）

同一原型的另一种摆法，文件名为 `<原型>--<构图>`（默认构图不带后缀）。分镜写了 `composition` 时，画页规范和视觉评审会优先取对应的这一张。

| 原型 | 构图 | 文件 | 教学要点 |
|---|---|---|---|
| `three-pillar` | `lead` | [SVG](three-pillar--lead.svg) · [PNG](three-pillar--lead.png) · [说明](three-pillar--lead.md) | 一主两辅：7 栏产品图 + 右侧两条细线短文 |
| `two-column-compare` | `tilted` | [SVG](two-column-compare--tilted.svg) · [PNG](two-column-compare--tilted.png) · [说明](two-column-compare--tilted.md) | 4:8 偏重一边：右侧深色出血 + 九点照度图 |
| `big-kpi` | `bottom-number` | [SVG](big-kpi--bottom-number.svg) · [PNG](big-kpi--bottom-number.png) · [说明](big-kpi--bottom-number.md) | 数字压底：300px 巨数 + 等比厚度色带 |
| `data-spotlight` | `chart-left` | [SVG](data-spotlight--chart-left.svg) · [PNG](data-spotlight--chart-left.png) · [说明](data-spotlight--chart-left.md) | 左图右数：光谱曲线 + 右侧窄栏结论 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。上文的八维评分只覆盖最初的 8 页，不含这 4 页。
