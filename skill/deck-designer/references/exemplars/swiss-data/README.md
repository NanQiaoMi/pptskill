# 范例页库：`swiss-data`（瑞士极简 / 数据新闻）

- **风格 DNA**：[`references/styles/swiss-data.md`](../../styles/swiss-data.md) ｜ **预设**：[`references/style-presets/swiss-data.json`](../../style-presets/swiss-data.json)
- **虚拟连贯题材**：《2026 城市通勤结构报告》——虚构「城市交通观测中心」对华东湾、西川带、南岭城、北原圈四大都市圈 2021—2026 年通勤时耗、轨道分担率与走廊效率的实测研究（所有数据均在页脚显式标注「示例数据」）。
- **核心设计示范**：纯白 `#FFFFFF` + 碳黑 `#0F0F10` + 唯一瑞士信号红 `#D92B2B`；Inter / 思源黑体全程无衬线与左对齐；严格 12 栏模块网格（`margin_x=64`, `gutter=24`, 单栏 74px）、绝对直角 `rx=0`、零阴影零渐变、图表即主视觉（直接标注零图例框、出版级三线表、4 列同刻度小图阵列）；全套 8 页仅封面克制使用 1 张高对比黑白建筑摄影（占比 12.5%，满足 ≥ 70% 纯数据/排版要求）。

## 范例页索引与教学要点

| # | 原型 ID（`archetype`） | 文件 | 构图母题与教学要点 | 配图 |
|---|---|---|---|---|
| 01 | `cover-hero` | [cover-hero.svg](cover-hero.svg) / [cover-hero.png](cover-hero.png) / [cover-hero.md](cover-hero.md) | 左上 `48×6` 信号红块 + 8+4 左对齐封面 + 单张黑白建筑摄影（含一抹信号红车门） | `images/cover-transit.jpg` (106 KB) |
| 02 | `big-kpi` | [big-kpi.svg](big-kpi.svg) / [big-kpi.png](big-kpi.png) / [big-kpi.md](big-kpi.md) | 112px 信号红单数冲击 + 右栏无框细线四圈均值对照（数值右对齐） | 无 |
| 03 | `data-spotlight` | [data-spotlight.svg](data-spotlight.svg) / [data-spotlight.png](data-spotlight.png) / [data-spotlight.md](data-spotlight.md) | 左 4 栏关键指标 + 右 8 栏直接标注直角横柱图（零图例框、严格比例） | 无 |
| 04 | `two-column-compare` | [two-column-compare.svg](two-column-compare.svg) / [two-column-compare.png](two-column-compare.png) / [two-column-compare.md](two-column-compare.md) | 双时点斜率图（2021 vs 2026），端点直接标注 + 单条信号红跃升线 | 无 |
| 05 | `table-matrix` | [table-matrix.svg](table-matrix.svg) / [table-matrix.png](table-matrix.png) / [table-matrix.md](table-matrix.md) | 出版级瑞士三线表（无竖框线、数字右对齐、左红标高亮领跑行） | 无 |
| 06 | `diagram-topology` | [diagram-topology.svg](diagram-topology.svg) / [diagram-topology.png](diagram-topology.png) / [diagram-topology.md](diagram-topology.md) | 4 列同刻度小图阵列（Small Multiples，共享 0—80% 纵轴与 2021—2026 横轴） | 无 |
| 07 | `timeline` | [timeline.svg](timeline.svg) / [timeline.png](timeline.png) / [timeline.md](timeline.md) | 水平精密时间轴（轴上定量时耗 + 轴下基建节点 + 右半平直浅灰提速期） | 无 |
| 08 | `summary-takeaways` | [summary-takeaways.svg](summary-takeaways.svg) / [summary-takeaways.png](summary-takeaways.png) / [summary-takeaways.md](summary-takeaways.md) | 左 7 栏细线编号三结论 + 右 4 栏平直浅灰优先动作带（`rx=0`） | 无 |

## 视觉评审记录（按 `references/visual-review.md` 八维量表）

自动化门禁：`deck_lint.py` **0 errors / 0 warnings**；`engine.py quality-check --stage final` **0 blocking errors**；本地字体渲染（`local_fonts_loaded=true`）；1 张配图合计 **106.4 KB**（≤ 300 KB）。

| 原型 | 焦点 | 留白 | 网格 | 字体 | 色彩 | 图像/载体 | 风格 | 远看 | 均分 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `cover-hero` | 5 | 4 | 5 | 5 | 5 | 5 | 5 | 5 | **4.88** |
| `big-kpi` | 5 | 4 | 5 | 4 | 5 | 4 | 5 | 5 | **4.63** |
| `data-spotlight` | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 4 | **4.88** |
| `two-column-compare` | 5 | 4 | 5 | 4 | 5 | 5 | 5 | 5 | **4.75** |
| `table-matrix` | 4 | 4 | 5 | 5 | 5 | 4 | 5 | 4 | **4.50** |
| `diagram-topology` | 5 | 4 | 5 | 4 | 5 | 5 | 5 | 4 | **4.63** |
| `timeline` | 5 | 4 | 5 | 4 | 5 | 4 | 5 | 5 | **4.63** |
| `summary-takeaways` | 4 | 5 | 5 | 4 | 5 | 4 | 5 | 4 | **4.50** |
| **整套均值** | | | | | | | | | **4.67** |

## 构图变体（M13 PR K）

同一原型的另一种摆法，文件名为 `<原型>--<构图>`（默认构图不带后缀）。分镜写了 `composition` 时，画页规范和视觉评审会优先取对应的这一张。

| 原型 | 构图 | 文件 | 教学要点 |
|---|---|---|---|
| `three-pillar` | `steps` | [SVG](three-pillar--steps.svg) · [PNG](three-pillar--steps.png) · [说明](three-pillar--steps.md) | 阶梯抬升：三级等比色块，底边出血 |
| `data-spotlight` | `chart-wide` | [SVG](data-spotlight--chart-wide.svg) · [PNG](data-spotlight--chart-wide.png) · [说明](data-spotlight--chart-wide.md) | 图表通栏：21 个季度折线 + 右上角数字 |
| `statement` | `margin-note` | [SVG](statement--margin-note.svg) · [PNG](statement--margin-note.png) · [说明](statement--margin-note.md) | 窄栏旁注：3 栏依据 + 9 栏大字 |
| `closing-cta` | `next-steps` | [SVG](closing-cta--next-steps.svg) · [PNG](closing-cta--next-steps.png) · [说明](closing-cta--next-steps.md) | 左题右步骤：三行事项 + 半年排期条 |

自动化检查：`deck_lint.py`（含 `--craft`）0 error / 0 warning；`engine.py quality-check --stage final` 0 error。上文的八维评分只覆盖最初的 8 页，不含这 4 页。
