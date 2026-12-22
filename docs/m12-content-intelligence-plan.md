# M12 计划：内容智能——先读懂文字，再决定版面与美感

> 状态：PR A #7、B #8、D #9、C #10、E #11 已合并；F 已完成待合并，用户盲选待完成，结果见 `evals/report.md`｜日期：2026-12-15（更新 2026-12-21）｜前置：M0–M11 已合入
>
> 已确认决定（2026-12-15）：
> - 本期做全部 PR A–F；
> - 6 份评测材料由 Claude 自写，内容虚构且无敏感信息，提交进仓库；
> - 逐页设计意图未达成时，把 `focal_hierarchy` 封顶为 3 分，不新增第 9 维。

> PR A 基线发现（2026-12-15，详见 `evals/README.md`）：
> - must_keep 覆盖、标题长度、粗略版式匹配在基线上已接近满分，M12 不再把它们当主要提升目标，只作防回退；
> - 第 1 轮视觉评审：ops-review 4.04、essay 4.02（门槛 4.2）。失分集中在等权多栏无主角、同构页重复、纯排版页缺视觉载体 → M12.3 / M12.4 是重点；
> - 数字追溯抓到 2 处原文没有的数字（编造年份、未标注的推导值）→ M12.3 `FACT_TRACE` 有必要；
> - `storyboard.schema.json` 的 slide 层是 `additionalProperties: false`，新增 `content_units` / `copy` / `design_intent` 需要同步改 schema；
> - `archetypes.md` §21.3 已有"内容意图 → 原型"表，M12.2 在它的基础上补硬约束，不另起一张表。

## 0. 目标

现在的 deck 已经"干净、不像模板"（lint 0 告警、视觉评审 ≥4.3），但"这页为什么长这样"主要靠模型画页时临场判断。M12 要让每一个设计决定都能追溯到原文：

- **这段文字是什么形状**（一个数字、一组对比、一串步骤、一句引语……）→ 决定用哪种版式；
- **哪个词或数字是主角** → 决定字号层级与视觉焦点；
- **整份材料的气质**（数据密度、情绪、可用图像）→ 决定推荐哪套风格；
- **这一页想让观众有什么感觉** → 画页前写下来，评审时逐页核对是否达成。

## 1. 现状诊断（根因）

基于对 `SKILL.md`、`narrative-patterns.md`、`interview.md`、`archetypes.md`、`style_samples.py`、`deck_lint.py` 与两套旗舰样例的阅读：

| # | 短板 | 现状证据 | 后果 |
|---|---|---|---|
| 1 | 内容理解是隐式的 | 从 `sources/*.md` 到 `outline.md` 只有"6 步"文字指导，没有中间产物记录每段文字的类型、权重、来源行 | 换一个模型或一次上下文压缩，理解就丢了；无法检查、无法复现 |
| 2 | 选版式只管"多样"，不管"合身" | 硬规则是"连续 3 页不同原型""去重数 ≥ n/2"；`ARCHETYPE_DIVERSITY` 只查重复 | 可能出现：只有 2 个要点却用 `three-pillar`（硬凑第三栏）、没有可锚数字却用 `big-kpi` |
| 3 | 屏幕文案缺"强调层级" | outline 只有"标题 / 支撑"两档；主角词、主角数字在画页时才临时决定 | 字号层级、颜色强调的依据不稳定，同类页面风格忽强忽弱 |
| 4 | 风格推荐与内容脱节 | `style_samples.py` 默认固定生成 keynote-apple / editorial-magazine / swiss-data，不看材料 | 数据密集的经营报告和抒情长文拿到同一组候选，用户要自己判断 |
| 5 | 美感意图没有前置 | 8 维评审是通用标准，事后打分 | 能判断"干不干净"，判断不了"这页有没有达到想要的感觉" |
| 6 | 事实保真靠自觉 | qa-checklist 只有"数字有来源/口径"一条人工勾选 | 文案压缩时数字被改写、四舍五入或张冠李戴，机器发现不了 |
| 7 | 没有评测集 | 只有 2 套旗舰样例作为基准 | 改了规则无法证明"整体更好"，只能凭单份 deck 的感觉 |

## 2. 方案总览

在现有 7 阶段里插入一个产物、加强三处，并补一套评测：

```text
① ingest → ② 访谈 → ②b 内容解析【新】content_map.json
                       ↓（每页引用 unit id）
③ 大纲 G1（附内容地图摘要）→ ④ 风格 G2（内容驱动推荐【新】）
→ ⑤ 分镜（原型匹配 + 文案强调 + 设计意图【新】）→ ⑥ 画页
→ ⑦b G4（新增 FACT_TRACE / ARCHETYPE_CONTENT_FIT lint + 意图核对）
```

原则：
- **不新增审核关**。内容地图随 G1 一起给用户看，不单独卡一道门。
- **确定性优先**：能用规则抽的（数字、单位、列表、顺序词、对比词、引语）先由脚本抽，模型只补语义判断，结果用 schema 校验。
- **推荐而非指定**：原型和风格都给"排序 + 理由"的前 3 名，保留设计判断空间，避免新的模板化。
- **不动 vendor，不加新依赖**（中文切分用标点与规则，不引 jieba；若后续确需新依赖，单独征求同意）。

## 3. 分阶段计划

### M12.0 评测集与基线（先做，用来证明后面的改动有效）

- 新建 `evals/inputs/`，6 份**自写、无敏感信息**的中文材料，覆盖不同"内容形状"：

  | ID | 类型 | 主要考验 |
  |---|---|---|
  | `ops-review` | 季度经营复盘（表格 + 大量数字） | 数字强调、图表、事实保真 |
  | `essay` | 观点长文（少数字、多论证与引语） | 引语页、留白、编辑气质 |
  | `training` | 操作培训（步骤、注意事项） | 流程/时间线原型匹配 |
  | `launch` | 产品发布（悬念、少而重的数字） | 揭示节奏、大字报 |
  | `case-study` | 客户案例（前后对比、引言） | before-after、证言 |
  | `meeting-notes` | 杂乱会议纪要（无结构、口语） | 抗噪：能否提炼出主张 |

- 新增 `evals/run_eval.py`：对每份输入跑到 `storyboard.json` 为止，统计可自动计算的指标（见 §5）；其中 2–3 份跑完整导出 + 视觉评审。
- **在任何改动前**用当前流程跑一遍，结果存 `evals/baseline/`（只存指标 JSON 与 contact sheet，不存大体积 SVG）。

### M12.1 内容解析：`content_map.json`

**新 schema `schemas/content_map.schema.json`**

- `deck`：`thesis`（一句话主张，≤30 字）、`data_density`（每千字数字个数）、`tone`（从固定词表选）、`image_availability`（有无可用原图/需生图）、`quote_ratio`。
- `units[]`：每个语义单元一条
  - `id`、`source_ref`（文件 + 行号范围）、`excerpt`（原文摘录）
  - `shape`：`quantity` / `trend` / `comparison` / `sequence` / `process` / `hierarchy` / `causal` / `parallel` / `quote` / `definition` / `case` / `claim`
  - `numbers[]`：`value`、`unit`、`context`、`raw`（原文写法，用于事实追溯）
  - `weight`：`core` / `support` / `detail`
  - `emotion`：`tension` / `relief` / `aspiration` / `warning` / `neutral`
  - `must_keep`：是否命中 `brief.must_keep`

**新脚本 `scripts/content_analyze.py`**

- `prepass`：确定性抽取，产出候选 units。规则包括：
  - 数字 + 单位 + 百分比 + 倍数 + 日期；
  - 有序标记（首先/其次/第一/1./Step）；
  - 对比标记（相比/而/vs/从…到…/之前之后）；
  - 并列列表、引号与"——某某"引语、定义句（"X 是…"）。
- `validate`：schema 校验，并检查每个 `numbers[].raw` 确实出现在 `source_ref` 指向的原文里。
- `summary`：生成给 G1 看的 Markdown 摘要（主张、核心单元、被丢弃的单元及原因）。

**流程改动**

- `SKILL.md` 新增阶段 ②b。
- `narrative-patterns.md` 的"6 步"改为基于 content_map：证据清单直接来自 `weight=core/support` 的 units。
- `outline.md` 每页增加一行 `- 内容单元：u03, u07`。
- `validate.py` 检查 outline 引用的 unit 存在，且所有 `must_keep` 单元都被某页引用。

### M12.2 内容形状 → 版式原型匹配

- 在 `archetypes.md` 新增"内容形状适配表"：每个原型写明**适合的形状**与**硬约束**，例如：

  | 原型 | 适合形状 | 硬约束 |
  |---|---|---|
  | `big-kpi` | `quantity` | 至少 1 个带单位与语境的数字，且 `weight=core` |
  | `three-pillar` | `parallel` | 恰好 3 个并列单元；2 个或 4 个时改用对比 / 列表类原型 |
  | `timeline` | `sequence` | ≥3 个有序单元，且带时间或阶段标记 |
  | `two-column-compare` / `before-after` | `comparison` | 两侧属性可一一对应 |
  | `statement` | `claim` / `quote` | 单一观点，≤50 字 |

- `storyboard.json` 每页新增 `content_units` 与 `fit_reason`。schema 是向后兼容的可选字段，旧 deck 不受影响。
- 新命令 `engine.py suggest-archetypes "$DECK"`：
  - 按 unit 形状、风格 DNA 的首选/避用表、节奏规则（不连续 3 页同原型）给每页排出前 3 名原型及理由；
  - 只作建议，不自动写 storyboard。
- 新 lint `ARCHETYPE_CONTENT_FIT`（storyboard 层）：违反硬约束时报 error，形状不在"适合"列时报 warning。

### M12.3 文案提炼、强调层级与事实追溯

- `storyboard.json` 每页新增 `copy`：
  - `headline`：观点句，单行 ≤26 字；
  - `hero`：本页唯一主角，是一个词或一个数字，并指向某个 unit；
  - `support[]`；
  - `emphasis[]`：需要加粗或换色的片段，每页 ≤2 处。
- 文案规则写入 `typography.md` / `design-rules.md`：
  - 标题写结论；
  - 数字保留原文口径，不擅自四舍五入；
  - 删减时保留主语、量词与限定词（如"试点团队中"）；
  - 不得出现原文没有的形容级别（如"颠覆性"）。
- 中文语义断行建议：`content_analyze.py linebreak` 用标点、助词（的/了/和）与短语边界给出 2–3 个断行候选，避免孤字。不引新依赖。
- 新 lint `FACT_TRACE`（svg 层）：SVG 中每个数字必须能匹配到 `content_map` 的 `numbers[]`。
  - 规范化 `1,200` / `1200` / `37%` / `三成` 等写法后比对；
  - 推导值（如"11.4 小时 ≈ 1.4 个工作日"）要在 storyboard 里登记 `derived` 及算式，否则报 error。
- 视觉评审打分前先运行 `FACT_TRACE`，事实错误不允许被"好看"掩盖。

### M12.4 内容驱动的风格推荐 + 逐页设计意图

**风格推荐**

- `style_samples.py --recommend`：用 `brief.purpose`、`content_map.deck` 的数据密度、情绪、引语比例、图像可得性、`delivery.mode` 给 4 套旗舰打分，输出排序与一句话理由。
- 默认生成排名前 3 的样稿，第 1 名标"推荐"；用户仍可任选。
- 打分规则写成可读的权重表（`references/style-presets/recommend.md`）并配单测，不做黑盒。

**设计意图**

- `storyboard.json` 每页新增 `design_intent`：
  - `focal`：指向 `copy.hero`；
  - `feeling`：从固定词表选 1 个，如 震撼 / 冷静 / 权威 / 温暖 / 紧张 / 释然 / 好奇；
  - `reading_path`：如 `hero→headline→support`；
  - `whitespace`：`generous` / `balanced` / `compact`，须与密度一致。
- 词表与"感觉 → 设计手段"对照写进 `design-rules.md`，例如：
  - 震撼：数字 ≥136px，周围留白 ≥40%；
  - 冷静：单色，细线，左对齐。
- `authoring-brief` 把每页意图注入 `authoring-prompt.md`。
- `visual_review packet` 在每页截图旁显示意图；评审需逐页写"意图是否达成"。
- 意图不达成时 `focal_hierarchy` 封顶 3 分，沿用 M11 的封顶机制，不新增维度、不改阈值。

### M12.5 回归与对比报告

- 用新流程重跑 `evals/`，生成 `evals/report.md`：
  - 新旧指标对照表；
  - 新旧 contact sheet 并排；
  - 盲评页：随机左右放置，不标新旧，交给用户挑。
- 两套旗舰样例补 `content_map.json` 与 storyboard 新字段，保持 lint 0 告警。
- 更新 `SKILL.md`、`AGENTS.md`、`README.md`，新增 ADR-009。

## 4. 交付节奏（每段一个 PR）

| PR | 内容 | 规模估计 | 依赖 |
|---|---|---|---|
| A | M12.0 评测集 + `run_eval.py` + 基线 | 中 | — |
| B | M12.1 content_map schema + `content_analyze.py` + outline 引用校验 | 大 | A |
| C | M12.2 适配表 + `suggest-archetypes` + `ARCHETYPE_CONTENT_FIT` | 中 | B |
| D | M12.3 copy / emphasis / 断行建议 + `FACT_TRACE` | 大 | B |
| E | M12.4 风格推荐 + 设计意图 + 评审核对 | 中 | B、C |
| F | M12.5 回归报告 + 样例回填 + 文档 / ADR | 中 | 全部 |

C 与 D 互不依赖，可以并行。每个 PR 都要：
- 本地全量 pytest 通过、`py_compile` 通过；
- attribution_guard 退出码 0；
- CI 全绿；
- 经用户确认后再合并。

## 5. 验收标准

**自动指标**（在 6 份评测输入上统计）

| 指标 | 目标 |
|---|---|
| `ARCHETYPE_CONTENT_FIT` error | 0 |
| `FACT_TRACE` error | 0 |
| `must_keep` 覆盖率 | 100% |
| deck_lint 告警 | 0 |
| 第 1 轮视觉评审 deck 均分（完整跑的 2 份，不返工） | ≥ 4.3，且比基线（4.04 / 4.02）高 ≥ 0.2 |
| 评审返工轮次 | 不多于基线 |

**人工**

- 盲评中新流程胜出 ≥ 4/6。
- 用户确认"推荐的风格是对的"≥ 5/6。

**回归**

- 现有 278 个测试全部通过。
- 旧 deck（无新字段）仍能走完全流程。
- 两套旗舰样例 lint 0 告警。

## 6. 风险与对策

| 风险 | 对策 |
|---|---|
| 流程变长、更慢 | 确定性 prepass 先抽，模型只补语义；不新增审核关 |
| 规则过多导致新的套路化 | 原型和风格都只给前 3 名 + 理由；硬约束只管"明显不合身" |
| 模型对内容形状判断错 | G1 附内容地图摘要，用户顺带纠正；`validate` 校验原文摘录真实存在 |
| 事实追溯误报（同义写法） | 数字规范化表 + `derived` 白名单；先以 warning 上线一轮再升 error |
| 评测集偏向作者口味 | 6 份覆盖不同形状，含 1 份杂乱材料；最终以用户盲评为准 |

## 7. 不在本期范围

- 真机（PowerPoint / Keynote / WPS）验收：仍由用户进行，与 M12 并行。
- 新增旗舰风格或新原型。
- 引入新的第三方依赖或外部 API。
