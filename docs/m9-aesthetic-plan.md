# deck-designer 审美系统升级计划（M9）

> 起草：Claude Opus 5.5 ｜ 执行：Antigravity Gemini 4 Neon（thought_level=high）｜ 审查与验收：Claude + 用户
> 基线：`feat/m8-transparent-cutouts @ 6f832f8`（已含 M7 生图管线 `image_pipeline.py`、M8 透明抠图）

## 0. 目标与验收标准

**目标**：让 skill 在**任何新题材**上都能稳定产出“设计师级”页面，而不是靠手工重画样例。

**问题根因**（基于 flowos / web-article / pdf-report 三套截图）：
1. 版面是“SaaS 后台模板”：卡片套卡片、药丸标签、进度条，每页 8–15 个小字块；
2. 字号过小（大量 12–16px @1280 画布），远看读不清；
3. 字体是默认 Segoe UI / 微软雅黑，无字体配对、无中文排版经营；
4. 风格只是换色板，没有“风格 DNA”（网格、构图母题、禁用手法）；
5. 质检只查合规（对比度、越界），不判断美感，能 0 warning 产出平庸页。

**验收标准（全部满足才算完成）**
- A1 4 套旗舰风格各有：风格 DNA 文档 + token + ≥8 张范例页（共 ≥32 张）。
- A2 由一个**只读 SKILL.md、不看本计划**的全新 Agent，产出 2 套不同题材 deck（各 8 页），全过程不手写 build 脚本。
- A3 新增“反模板”lint 全部通过；视觉评审每页 ≥ 4.0/5，任何单项不得 < 3。
- A4 导出 PPTX 在本机打开时字体不被替换（嵌入或随包字体二选一，Wave 0 定）。
- A5 全量 pytest 通过、离线可跑（生图/字体走 fixture）；`attribution_guard.py` exit 0；CI 绿。
- A6 **最终由用户看截图拍板**（G4 审美关），不达标回到对应 Wave 返工。

## 1. 四套旗舰风格（替代“只换颜色”的旧预设）

| id | 名称 | 风格 DNA 要点 | 字体配对（开源） | 图像 |
|---|---|---|---|---|
| `keynote-apple` | 苹果发布会式 | 12 栏、极大留白；一页一句话；标题 72–120px；产品/实物大图为主角；几乎无卡片、无边框 | Inter Display + 思源黑体 SC Heavy/Regular | 摄影级产品渲染、浅景深、纯色舞台 |
| `editorial-magazine` | 杂志编辑风 | 不对称 6+6 / 8+4 网格；衬线大标题；首字下沉/大号引语；图文出血；细线分隔替代卡片 | Source Serif 4 / 思源宋体 SC + 思源黑体 SC | 胶片质感人文摄影、编辑插画 |
| `swiss-data` | 瑞士极简/数据新闻 | 严格模块网格；黑白 + 单一强调色；左对齐；图表即主视觉（标注式图表、直接标签不用图例） | Inter + 思源黑体 SC；数字用 tabular-nums | 极少用图；必要时为抽象几何/黑白照片 |
| `cn-launch-stage` | 国内大厂发布会 | 深色舞台、强中心构图；超大数字冲击页；渐变光效与 3D 质感主视觉；章节页大字报 | 思源黑体 SC Heavy + Inter | 3D 渲染物件、光带、透明抠图（复用 M8） |

旧 8 套预设保留，标记为 `tier: legacy`，G2 默认只从旗舰 4 套里选。

## 2. 分阶段任务（Wave）

文件所有权严格互斥，并行任务之间不改同一文件。每个任务都必须：新增/更新测试、跑 `.venv/bin/pytest -q`、跑 `attribution_guard.py`、**不改 `vendor/ppt-master/`**、不 commit（由 Claude 审查后统一提交）。

### Wave 0 · 技术探针（1 个 Neon，串行，约 0.5 天）
- **S1 字体嵌入**：验证能否把子集化 TTF（fontTools）写入 PPTX `p:embeddedFontLst` 并在 macOS PowerPoint/Keynote 打开不被替换；CJK 子集后体积。结论写 `docs/spikes/font-embedding.md`，给出 **嵌入** 或 **随包字体 + 安装说明** 的二选一建议。
- **S2 截图字体**：Chrome 无头渲染 SVG 时如何加载仓库内字体（`@font-face` 包装 HTML 或本地字体目录）。
- **S3 字体获取**：OFL 字体的官方下载源、版本、sha256（Inter、Source Serif 4、思源黑体 SC、思源宋体 SC）。
- 产出只有文档 + 原型脚本（放 `docs/spikes/`），Claude 审核后定案。

### Wave 1 · 基础能力（4 个 Neon 并行）
| 任务 | 拥有的文件 | 内容 |
|---|---|---|
| **T1 排版系统** | `scripts/fetch_fonts.sh`、`fonts.lock.json`、`skill/.../scripts/fonts.py`、`skill/.../references/typography.md`、`snapshot.py`、`tests/test_fonts.py` | 字体拉取+校验（`work/`/`.fonts/` gitignore）；子集化+嵌入（或随包）；snapshot 使用同款字体；typography.md：字号阶梯（标题 ≥44px、正文 ≥22px、注释 ≥16px @1280）、中文行高 1.5–1.7、标题字距 -1%～-2%、中英文混排空格、标点避头尾、数字等宽 |
| **T2 风格 DNA** | `references/styles/<id>.md`×4、`references/style-presets/<id>.json`×4、`schemas/style.schema.json`、`validate.py`、`style_samples.py`、`tests/test_style_presets_and_samples.py` | 每套 DNA：网格、字号阶梯、构图母题 5 条、**禁用手法清单**、配色角色、图像 rendering prompt 段落、图表样式、动效语言；schema 增加 `type.roles`(display/heading/body/numeric/caption)、`grid`、`signature_moves`、`forbidden`、`tier`；G2 样稿页改为每套展示 封面+数据页+图文页 3 张 |
| **T3 反模板 lint** | `deck_lint.py`、`tests/test_deck_lint_and_snapshot.py`、`references/qa-checklist.md` | 新规则（可被风格 DNA 覆盖阈值）：`MIN_FONT_SIZE`、`TEXT_BLOCK_COUNT`(≤6)、`CARD_COUNT`(≤3/页)、`NESTED_CARD`(禁止)、`PILL_TAG_COUNT`、`KICKER_REPETITION`(全大写英文眉题全 deck ≤30%)、`WHITESPACE_RATIO`、`ARCHETYPE_DIVERSITY`、`FONT_ROLE_MISMATCH`(用了 DNA 外字体) |
| **T4 视觉评审闭环** | `skill/.../scripts/visual_review.py`、`references/visual-review.md`、`tests/test_visual_review.py` | 评分表 8 维（焦点/层级、留白、网格对齐、字体经营、色彩克制、图像质量与融合、风格一致性、远看可读性），1–5 分锚点描述；脚本生成评审包（单页截图 + 对应范例页 + DNA 摘要 + 评分表）→ Agent 用视觉能力打分写回 `validation/visual_review.json`；`--check` 按阈值判定 PASS/FAIL 并列出返工页与归属层 |

### Wave 2 · 范例库 + 集成（3 个 Neon 并行）
| 任务 | 拥有的文件 | 内容 |
|---|---|---|
| **T5a 范例页**（keynote-apple + cn-launch-stage） | `references/exemplars/keynote-apple/**`、`references/exemplars/cn-launch-stage/**` | 每套 8 张：cover-hero、section-break、statement、big-kpi、split-media、data-spotlight、before-after/two-column-compare、closing-cta；需要图的用 `image_pipeline.py` 生成；每张附 PNG 与 `notes.md`（为什么这样排）；全部过 T3 lint 与 T4 评审 ≥4.3 |
| **T5b 范例页**（editorial-magazine + swiss-data） | `references/exemplars/editorial-magazine/**`、`references/exemplars/swiss-data/**` | 同上（swiss-data 以图表页为主：annotated-bar、slope、small-multiples、table-matrix） |
| **T6 集成** | `engine.py`、`SKILL.md`、`design-rules.md`、`archetypes.md`、`README.md`、`tests/test_engine.py`、`tests/test_integration_pipeline.py` | `authoring-brief` 注入：风格 DNA + 本 deck 用到的原型对应范例 SVG（few-shot）+ typography 规则 + 禁用清单；export 后自动字体嵌入/打包；SKILL.md 工作流新增「G3.5 视觉评审」与返工协议；design-rules 删除与新规则冲突的“卡片化”建议 |

### Wave 3 · 冷启动验收（2 个 Neon 并行 + Claude 审查）
- **T7** 全新 Agent 只读 SKILL.md，用 `cn-launch-stage` 重做 FlowOS 发布会（8 页）。
- **T8** 全新 Agent 只读 SKILL.md，用 `editorial-magazine` 或 `swiss-data` 做一个新题材（例：《2026 城市咖啡消费报告》8 页）。
- 两者都必须走完 G1–G4 + 视觉评审，产物放 `samples/<name>/`；Claude 逐页看截图复核，**用户最终拍板**。不过关的页按 `owning_layer` 回到 T2/T5/T6 修规则，而不是手修 SVG。

## 3. 编排与风险

- **执行者**：每个任务 `delegate_task` → provider `antigravity`（多账号实例轮换以分摊配额）、model `gemini-4-neon`、`thought_level=high`；并行任务各用独立 worktree（避免与正在进行的其他会话互相覆盖），Claude 审查后合入集成分支。
- **Claude 职责**：拆分与派发、逐份审查 diff 与截图、亲跑 pytest / guard / lint、提交与 PR、汇报时区分“已核实采纳 / 驳回 / 无法验证”。
- **分支**：从 `feat/m8-transparent-cutouts` 切 `feat/m9-aesthetic-system`（堆叠在 PR #1 链路之上），最终一个 PR。
- **风险**
  - 字体体积：思源 CJK 单字重 ~16MB → 必须子集化；嵌入在 PowerPoint 不生效时退回随包字体。
  - 生图配额/波动：范例页图片生成后**入库固化**，测试只用 fixture。
  - Neon 配额耗尽（上轮出现过）：任务可中断续跑；每个任务结束必须留下可运行状态。
  - 审美主观：以“范例页 + 评分表 + 用户拍板”三重锚定，避免模型自评虚高。
- **工作量估计**：Wave0 0.5 天，Wave1 1–1.5 天，Wave2 1.5 天，Wave3 1 天（含返工）。
