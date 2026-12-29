# 范例页库：`editorial-magazine`（杂志编辑风）

- **风格 DNA**：[`references/styles/editorial-magazine.md`](../../styles/editorial-magazine.md) ｜ **预设**：[`references/style-presets/editorial-magazine.json`](../../style-presets/editorial-magazine.json)
- **虚拟连贯题材**：《慢城十年：小城的手作复兴》——虚构江南小城「青溪镇」2016—2026 年间老窑、竹纸、植物染与返乡匠人的十年深度专题（全部人物与数据为示例虚构）。
- **核心设计示范**：暖棉纸底 `#F5F0E6` + 墨黑 `#1B1917` + 赤陶红 `#A63D2F`；Source Serif 4 / 思源宋体标题配 Inter / 思源黑体正文；12 栏不对称 8+4 / 5+7 网格、`1px` 印刷细线替代卡片、零圆角零阴影、胶片纪实摄影出血与首字下沉。

## 范例页索引与教学要点

| # | 原型 ID（`archetype`） | 文件 | 构图母题与教学要点 | 配图 |
|---|---|---|---|---|
| 01 | `cover-hero` | [cover-hero.svg](cover-hero.svg) / [cover-hero.png](cover-hero.png) / [cover-hero.md](cover-hero.md) | 真正的杂志封面：刊名 236px 横贯版面，照片贴右下角，标题和刊期排在左下。 | `images/cover-kiln.jpg` (100 KB) |
| 02 | `editorial-spread` | [editorial-spread.svg](editorial-spread.svg) / [editorial-spread.png](editorial-spread.png) / [editorial-spread.md](editorial-spread.md) | 5+7 顶右双出血人文摄影跨页 + 赤陶首字下沉 | `images/spread-potter.jpg` (122 KB) |
| 03 | `pull-quote` | [pull-quote.svg](pull-quote.svg) / [pull-quote.png](pull-quote.png) / [pull-quote.md](pull-quote.md) | 引号当插图：440px 的引号单独占左栏，三行 80px 的话从第 3 栏开始，署名在细线下面。 | 无 |
| 04 | `split-media` | [split-media.svg](split-media.svg) / [split-media.png](split-media.png) / [split-media.md](split-media.md) | 镜像左出血摄影 + 右栏细线双指标（无卡片） | `images/split-weaving.jpg` (144 KB) |
| 05 | `full-bleed-overlay` | [full-bleed-overlay.svg](full-bleed-overlay.svg) / [full-bleed-overlay.png](full-bleed-overlay.png) / [full-bleed-overlay.md](full-bleed-overlay.md) | 全幅暮色纪实摄影 + 左下深墨渐变安全区（全套唯一暗调高潮） | `images/overlay-dusk.jpg` (148 KB) |
| 06 | `statement` | [statement.svg](statement.svg) / [statement.png](statement.png) / [statement.md](statement.md) | 把关键的一个字放大：全文只有一个字用砖红，同一个字放大到 660px 垫在后面，颜色只比纸深一点。 | 无 |
| 07 | `timeline` | [timeline.svg](timeline.svg) / [timeline.png](timeline.png) / [timeline.md](timeline.md) | 数字自己长大：四个年份的数字，字的面积按数量等比（字号随平方根变），站在同一条线上。 | 无 |
| 08 | `closing-cta` | [closing-cta.svg](closing-cta.svg) / [closing-cta.png](closing-cta.png) / [closing-cta.md](closing-cta.md) | 杂志封底 Colophon + 明确驻地行动邀请 + 3:4 静物回环 | `images/closing-tea.jpg` (67 KB) |
| 09 | `big-kpi` | [big-kpi.svg](big-kpi.svg) · [PNG](big-kpi.png) · [说明](big-kpi.md) | 七十二根线：右边正好七十二根细线，像一摞毛边纸，一根对应一道工序。 | 无 |
| 10 | `data-spotlight` | [data-spotlight.svg](data-spotlight.svg) · [PNG](data-spotlight.png) · [说明](data-spotlight.md) | 用细线排出一窑火：半小时一根竖线，上面压一条实线，最高点标一个圆点，数字放在曲线让出来的左上角。 | 无 |
| 11 | `section-break` | [section-break.svg](section-break.svg) · [PNG](section-break.png) · [说明](section-break.md) | 整页砖红：砖红铺满，纸色标题压在上面，右侧垫一个同色系的大字。 | 无 |
| 12 | `process-flow` | [process-flow.svg](process-flow.svg) · [PNG](process-flow.png) · [说明](process-flow.md) | 五步画成五个剪影：每一步画出当时的样子：泥团、直筒、碗坯、上釉、成品；只有成品是砖红。 | 无 |

## 视觉评审记录（按 `references/visual-review.md` 八维量表）

自动化门禁：`deck_lint.py` **0 errors / 0 warnings**；`engine.py quality-check --stage final` **0 blocking errors**；本地字体渲染（`local_fonts_loaded=true`）；5 张配图合计 **581.6 KB**（单张均 ≤ 148 KB）。

| 原型 | 焦点 | 留白 | 网格 | 字体 | 色彩 | 图像/载体 | 风格 | 远看 | 均分 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `editorial-spread` | 5 | 4 | 5 | 5 | 5 | 5 | 5 | 5 | **4.88** |
| `split-media` | 5 | 4 | 5 | 5 | 5 | 5 | 5 | 4 | **4.75** |
| `full-bleed-overlay` | 5 | 5 | 5 | 4 | 5 | 5 | 4 | 5 | **4.75** |
| `closing-cta` | 5 | 5 | 5 | 4 | 5 | 5 | 5 | 5 | **4.88** |

## 构图变体（M13 PR K）

同一原型的另一种摆法，文件名为 `<原型>--<构图>`（默认构图不带后缀）。分镜写了 `composition` 时，画页规范和视觉评审会优先取对应的这一张。

| 原型 | 构图 | 文件 | 教学要点 |
|---|---|---|---|
| `three-pillar` | `rows` | [SVG](three-pillar--rows.svg) · [PNG](three-pillar--rows.png) · [说明](three-pillar--rows.md) | 左题右列：竖栏标题 + 三行图文 |
| `two-column-compare` | `stacked` | [SVG](two-column-compare--stacked.svg) · [PNG](two-column-compare--stacked.png) · [说明](two-column-compare--stacked.md) | 上下两行：3 格对 76 格的数量图 |
| `cover-hero` | `half-bleed` | [SVG](cover-hero--half-bleed.svg) · [PNG](cover-hero--half-bleed.png) · [说明](cover-hero--half-bleed.md) | 半幅出血：右 7 栏夜景 + 左栏竖向标题 |
| `pull-quote` | `portrait` | [SVG](pull-quote--portrait.svg) · [PNG](pull-quote--portrait.png) · [说明](pull-quote--portrait.md) | 人像配语：左侧照片出血 + 右侧大引语 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。上文的八维评分只覆盖最初的 8 页，不含这 4 页。

## M20 重做

`cover-hero`、`statement`、`pull-quote`、`timeline`、`big-kpi`、`data-spotlight`、`section-break`、`process-flow` 这几页在 M20 重画：主角放大、数据按比例画进画面、页脚小字从 16px 提到 18px。八维评分是重做前的，重做的页没有重新打分，所以已从表里去掉。
