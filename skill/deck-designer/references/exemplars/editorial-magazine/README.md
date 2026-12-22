# 范例页库：`editorial-magazine`（杂志编辑风）

- **风格 DNA**：[`references/styles/editorial-magazine.md`](../../styles/editorial-magazine.md) ｜ **预设**：[`references/style-presets/editorial-magazine.json`](../../style-presets/editorial-magazine.json)
- **虚拟连贯题材**：《慢城十年：小城的手作复兴》——虚构江南小城「青溪镇」2016—2026 年间老窑、竹纸、植物染与返乡匠人的十年深度专题（全部人物与数据为示例虚构）。
- **核心设计示范**：暖棉纸底 `#F5F0E6` + 墨黑 `#1B1917` + 赤陶红 `#A63D2F`；Source Serif 4 / 思源宋体标题配 Inter / 思源黑体正文；12 栏不对称 8+4 / 5+7 网格、`1px` 印刷细线替代卡片、零圆角零阴影、胶片纪实摄影出血与首字下沉。

## 范例页索引与教学要点

| # | 原型 ID（`archetype`） | 文件 | 构图母题与教学要点 | 配图 |
|---|---|---|---|---|
| 01 | `cover-hero` | [cover-hero.svg](cover-hero.svg) / [cover-hero.png](cover-hero.png) / [cover-hero.md](cover-hero.md) | 报眉通栏 + 8+4 不对称封面 + 右栏 3:4 纪实静物图 | `images/cover-kiln.jpg` (100 KB) |
| 02 | `editorial-spread` | [editorial-spread.svg](editorial-spread.svg) / [editorial-spread.png](editorial-spread.png) / [editorial-spread.md](editorial-spread.md) | 5+7 顶右双出血人文摄影跨页 + 赤陶首字下沉 | `images/spread-potter.jpg` (122 KB) |
| 03 | `pull-quote` | [pull-quote.svg](pull-quote.svg) / [pull-quote.png](pull-quote.png) / [pull-quote.md](pull-quote.md) | 衬线大引语 + 对角赤陶锚点 + 右栏直角浅亚麻侧注带（`rx=0`） | 无 |
| 04 | `split-media` | [split-media.svg](split-media.svg) / [split-media.png](split-media.png) / [split-media.md](split-media.md) | 镜像左出血摄影 + 右栏细线双指标（无卡片） | `images/split-weaving.jpg` (144 KB) |
| 05 | `full-bleed-overlay` | [full-bleed-overlay.svg](full-bleed-overlay.svg) / [full-bleed-overlay.png](full-bleed-overlay.png) / [full-bleed-overlay.md](full-bleed-overlay.md) | 全幅暮色纪实摄影 + 左下深墨渐变安全区（全套唯一暗调高潮） | `images/overlay-dusk.jpg` (148 KB) |
| 06 | `statement` | [statement.svg](statement.svg) / [statement.png](statement.png) / [statement.md](statement.md) | 纯排版大字宣言 + 单字赤陶点睛 + `2px` 墨线与编者短评 | 无 |
| 07 | `timeline` | [timeline.svg](timeline.svg) / [timeline.png](timeline.png) / [timeline.md](timeline.md) | 细线横排年谱（左年份 + 中叙事 + 右量级数字 + 末行浅亚麻高亮） | 无 |
| 08 | `closing-cta` | [closing-cta.svg](closing-cta.svg) / [closing-cta.png](closing-cta.png) / [closing-cta.md](closing-cta.md) | 杂志封底 Colophon + 明确驻地行动邀请 + 3:4 静物回环 | `images/closing-tea.jpg` (67 KB) |

## 视觉评审记录（按 `references/visual-review.md` 八维量表）

自动化门禁：`deck_lint.py` **0 errors / 0 warnings**；`engine.py quality-check --stage final` **0 blocking errors**；本地字体渲染（`local_fonts_loaded=true`）；5 张配图合计 **581.6 KB**（单张均 ≤ 148 KB）。

| 原型 | 焦点 | 留白 | 网格 | 字体 | 色彩 | 图像/载体 | 风格 | 远看 | 均分 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `cover-hero` | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 4 | **4.88** |
| `editorial-spread` | 5 | 4 | 5 | 5 | 5 | 5 | 5 | 5 | **4.88** |
| `pull-quote` | 5 | 5 | 5 | 5 | 5 | 4 | 5 | 5 | **4.88** |
| `split-media` | 5 | 4 | 5 | 5 | 5 | 5 | 5 | 4 | **4.75** |
| `full-bleed-overlay` | 5 | 5 | 5 | 4 | 5 | 5 | 4 | 5 | **4.75** |
| `statement` | 5 | 5 | 5 | 5 | 5 | 4 | 5 | 5 | **4.88** |
| `timeline` | 4 | 4 | 5 | 5 | 5 | 4 | 5 | 4 | **4.50** |
| `closing-cta` | 5 | 5 | 5 | 4 | 5 | 5 | 5 | 5 | **4.88** |
| **整套均值** | | | | | | | | | **4.80** |

## 构图变体（M13 PR K）

同一原型的另一种摆法，文件名为 `<原型>--<构图>`（默认构图不带后缀）。分镜写了 `composition` 时，画页规范和视觉评审会优先取对应的这一张。

| 原型 | 构图 | 文件 | 教学要点 |
|---|---|---|---|
| `three-pillar` | `rows` | [SVG](three-pillar--rows.svg) · [PNG](three-pillar--rows.png) · [说明](three-pillar--rows.md) | 左题右列：竖栏标题 + 三行图文 |
| `two-column-compare` | `stacked` | [SVG](two-column-compare--stacked.svg) · [PNG](two-column-compare--stacked.png) · [说明](two-column-compare--stacked.md) | 上下两行：3 格对 76 格的数量图 |
| `cover-hero` | `half-bleed` | [SVG](cover-hero--half-bleed.svg) · [PNG](cover-hero--half-bleed.png) · [说明](cover-hero--half-bleed.md) | 半幅出血：右 7 栏夜景 + 左栏竖向标题 |
| `pull-quote` | `portrait` | [SVG](pull-quote--portrait.svg) · [PNG](pull-quote--portrait.png) · [说明](pull-quote--portrait.md) | 人像配语：左侧照片出血 + 右侧大引语 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。上文的八维评分只覆盖最初的 8 页，不含这 4 页。
