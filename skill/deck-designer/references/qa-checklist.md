# G4 质量自检清单（Stage ⑦b）

G4 是交付前的最后一道人工审核关。它不是“再跑一遍报错”，而是同时检查：

1. **技术可交付**：SVG/动画/pptx 是否合法、分组是否对齐、bounds 是否重叠；
2. **设计规则**：节奏、密度、字号、对比度、动画纪律是否达标；
3. **真实观感**：截图里的对齐、留白、层级、图文关系和整份节奏是否像设计师做的。

只有三层都通过，且用户确认，G4 才能放行。

> 铁律：`vendor/ppt-master/` 只读。任何修复都落在
> `outline.md` / `style.json` / `storyboard.json` / `svg_output/*.svg` /
> `animations.json` 这些我们自己的文件上。

---

## 0. 运行约定

在仓库根目录执行；如果 skill 被软链到 `~/.claude/skills/deck-designer`，
把 `SKILL_DIR` 指向软链目标或仓库内的 `skill/deck-designer`。

```bash
REPO_ROOT="/path/to/pptskill"
SKILL_DIR="$REPO_ROOT/skill/deck-designer"
PY="$REPO_ROOT/.venv/bin/python"
DECK="$REPO_ROOT/work/<deck>"

# 没有 .venv 时退回系统 Python
command -v "$PY" >/dev/null 2>&1 || PY=python3
```

工作目录必须是 `work/<deck>/`，不要在 skill 目录或 vendor 里生成产物。
G4 需要读取：

```text
<deck>/
├── brief.json
├── outline.md
├── style.json
├── storyboard.json
├── animations.json
├── authoring-prompt.md
├── svg_output/*.svg
├── notes/*.md
├── validation/
│   ├── svg_quality_report.json
│   └── deck_lint.json
├── exports/*.pptx
├── snapshots/
│   ├── *.png
│   └── contact_sheet.png
└── qa-report.md
```

---

## 1. 第一层：技术与 SVG 契约

### 1.1 命令

```bash
$PY "$SKILL_DIR/scripts/engine.py" check-env
$PY "$SKILL_DIR/scripts/engine.py" quality-check "$DECK" --stage final --json
$PY "$SKILL_DIR/scripts/engine.py" verify-alignment "$DECK" --json
$PY "$SKILL_DIR/scripts/engine.py" validate-animations "$DECK"
```

画页过程中用 `engine.py check-pages`（技术质检和设计规则一起跑）；G4 必须用 `--stage final`。

### 1.2 通过标准

| 检查 | 通过条件 |
|---|---|
| `check-env` | Python ≥3.10、引擎 6.11.0、attribution guard 0、核心依赖齐全 |
| `quality-check --stage final` | 退出码 0；`validation/svg_quality_report.json` 中 `errors == 0`（注：旗舰风格使用本地 OFL 字体如 `'Inter'` / `'Source Serif 4'` 时，每页出现非阻断 `[WARN] non-PPT-safe typeface` 为预期提示，将在 `engine.py export` 字体嵌入步骤解决） |
| `verify-alignment` | `ok == true`；页数与 storyboard 一致；每个非 decor unit 是直接根 `<g id>` |
| `validate-animations` | 退出码 0；`animations.json` 合法 |
| attribution guard | 退出码 0；vendor 无改动 |

`verify-alignment` 还会检查：

- 根 `<svg>` 的 `viewBox`、`lang`、`data-pptx-page-role`、`font-family`；
- 每个锚点组有正的 `data-pptx-bounds="x y w h"`；
- bounds 不越出画布；
- 普通直接根组之间重叠不超过 1px；
- 缺页、多页、重复组 ID、无法解析的 SVG。

### 1.3 失败时

| 报错关键词 | 归属层 | 处理 |
|---|---|---|
| `missing SVG page` / `unexpected SVG page` | `svg` | 补齐或删除页面，文件名必须等于 `<slide id>.svg` |
| `required direct-root <g id=...>` | `svg` | 在对应页创建直接根组，ID 与 unit 完全一致 |
| `data-pptx-bounds` / `overlaps` / `beyond the canvas` | `svg` | 改该页构图边界，不要改检查器 |
| `viewBox` / `lang` / `data-pptx-page-role` / `font-family` | `svg` | 修根节点属性 |
| 动画校验失败 | `motion` | 先修 storyboard 的角色/顺序，再重新编译 animations |
| 禁用效果/hero 过多 | `motion` | 改 `storyboard.json` 的 `motion.units`，重编译 |

第一层不通过，**不要进入看图**。技术错误会让截图和导出都失真。

---

## 2. 第二层：设计规则（`deck_lint.py`）

### 2.1 命令

```bash
$PY "$SKILL_DIR/scripts/deck_lint.py" "$DECK" \
  --json \
  -o "$DECK/validation/deck_lint.json" \
  --md "$DECK/qa-report.md"
```

- 退出码 `0`：没有 `error`（可以有 warning）；
- 退出码 `1`：至少一个 `error`；
- 默认写 `<deck>/validation/deck_lint.json`；
- `--md` 写一份 Gate G4 Markdown 报告骨架；
- `--no-output` 可关闭 JSON 落盘。

### 2.2 规则总表

#### 基础设计纪律

| Code | 严重度 | `owning_layer` | 典型修复 |
|---|---|---|---|
| `CONSECUTIVE_ARCHETYPE` | error | `storyboard` | 连续 3 页同版式；换 `archetype` 或插入呼吸页 |
| `TEXT_DENSITY_EXCEEDED` | warning/error | `svg` / `outline` | 删字、拆页；标题 >32 warning，>45 error |
| `FONT_HIERARCHY_TOO_MANY_SIZES` | warning/error | `svg` | 内容页 4 档 warning，≥5 档 error；合并层级 |
| `LOW_CONTRAST` | error | `style` / `svg` | 改色板或卡片底色；正文 ≥4.5:1，大字 ≥3.0:1 |
| `MOTION_DISCIPLINE` | error/warning | `motion` | hero >1、语言混用、禁用效果、连续强转场 |
| `GROUP_ID_MISMATCH` | error | `svg` | animations 引用的组不存在，或 SVG 缺组/多页 |
| `BOUNDS_OVERLAP` | error | `svg` | 普通模块 bounds 重叠或越界 |
| `CUTOUT_NOT_DECORATION` | error | `svg` | 透明抠图素材必须放进 `data-pptx-role="decoration"` 组 |
| `CUTOUT_NOT_TRANSPARENT` | error | `storyboard` | 抠图 PNG 没有 alpha 通道；重新 `generate` + `select` |
| `CUTOUT_ASPECT_MISMATCH` | error | `svg` | `<image>` 宽高比与裁剪后 PNG 偏差 >3%；按 PNG 实际比例改宽高 |
| `CUTOUT_OVER_TEXT` | warning | `svg` | 不透明度 >0.35 的抠图压住正文锚点；移开或降到 ≤0.35 |
| `CUTOUT_BUDGET` | warning | `storyboard` | 单页抠图 >2 个；只保留最有力的 |
| `ASSET_PLAN_MISSING` | warning | `storyboard` | 用户允许配图，却没有任何图片，也没写原因；运行 `image_pipeline.py suggest` 或填 `imagery.none_reason` |
| `ASSET_NOT_PLACED` | warning | `svg` / `storyboard` | 图片没生成，或生成了但没放到页面上；补上，或用 `fallback` 移除并记录原因 |
| `ASSET_TOO_SMALL` | warning | `svg` | 素材长边 < 90px，像贴纸；放大或删掉 |
| `ASSET_LOW_CONTRAST` | warning | `storyboard` | 素材与底色几乎分不开；换另一张候选，或要求边缘光 / 更深的材质 |
| `ASSET_SET_MIXED` | warning | `storyboard` | 不同素材超过风格上限，或没有共用素材设定；用 `reuse_of` 复用，或补 `imagery.set_direction` |
| `ASSET_AGAINST_CHOICE` | warning | `storyboard` | 图片与用户在访谈中的选择（`brief.imagery`）不符 |

#### 反模板 / 审美纪律规则（Anti-Template Aesthetics）

默认阈值集中在 `deck_lint.py` 的 `DEFAULT_LINT_CONFIG`，可由 `style.json` 中的 `forbidden`、`type.roles` 自动收紧，或由 `lint_overrides` 按风格 DNA 显式覆盖。

| Code | 严重度 | 默认阈值 | `owning_layer` | 按风格 DNA 修复（不要藏掉规则） |
|---|---|---|---|---|
| `MIN_FONT_SIZE` | warning | 注释/可见字 <16px；正文段 <20px；页脚/页码 <12px（识别 `footer`/`page` 组，≥12px 豁免；计入祖先字号与 `transform scale`） | `svg` | **删字、拆页或改用更简洁版式**，把正文拉回 ≥20px、标签 ≥16px；不要用缩放组缩小字号，也不要把正文塞进 `footer` 组躲避检查 |
| `LINE_BREAK` | error / warning | 逗号、句号、后引号等排在行首，或前引号、前括号留在行尾，或“30”和“%”分在两行（error）；末行只剩 1 个汉字（warning）。竖排标题不算 | `svg` | **改断行位置**：按意思断，用 `content_analyze.py linebreak` 取建议；不要靠缩字号硬塞 |
| `COLOUR_ONLY_KEY` | warning | 页面用颜色名解释图形（“红色是发错的”），而红绿色盲看这种颜色和旁边的颜色几乎一样 | `svg` | **给重点加第二线索**：斜纹、裂纹、描边、缺口或直接标注，并写进说明（“带斜纹的红格是发错的”） |
| `VENUE_FONT_SIZE` | warning | 仅在 `brief.delivery.venue` 为 `room`（正文 24px、标签与图例 22px）或 `hall`（32px、28px）时检查 | `svg` | **先删字再放大**；放不下就拆页 |
| `TEXT_BLOCK_COUNT` | warning / error | 单页独立文本块 >6 warning，>9 error（按组与空间邻近聚类） | `svg` | **合并零碎信息或拆成两页**，每页只留 ≤6 个清晰阅读单元（如“标题 + 主体 + 1 条支撑”）；不要把 10 块仪表盘文字硬塞进 `decoration` 组 |
| `CARD_COUNT` | warning | 含文字的容器矩形 >3 张/页（若 `style.forbidden` 禁用卡片则上限为 0） | `svg` | **撤掉“万事皆卡片”的盒子网格**；按所选风格 DNA 改用开放排版、细分隔线、编号分栏、左右图文分割或大数字锚点 |
| `NESTED_CARD` | warning / error | 容器套容器（深度 ≥2 warning，正文深度 ≥3 error） | `svg` | **拍平嵌套盒子**，最多保留 1 层表面容器；用字号反差、留白和细线表达次级指标，不要“大卡片里套小卡片” |
| `PILL_TAG_COUNT` | warning | 含文字的胶囊标签（`h ≤ 40` 且 `rx ≥ 0.4h`）>2 个/页（`style.forbidden` 禁用胶囊时上限为 0） | `svg` | **去掉多余胶囊徽章**；改成纯文本元数据、行内分隔点（`·`）或无边框序号，避免 SaaS 后台观感 |
| `KICKER_REPETITION` | warning | 整份 deck 超过 30% 页面出现小号全大写英文眉标（deck 级检查） | `svg` | **删掉模板化的全大写英文眉标**（如每页顶部的 `THE COST OF ...`）；仅在章节转折页按需保留，其余页直接用主标题和版式节奏开场 |
| `WHITESPACE_RATIO` | warning | 安全区内文字 + 实心形状并集覆盖率 >65%（排除全幅底色与 `<image>`） | `svg` | **主动释放 ≥35% 呼吸留白**：去掉整块实心底板、删去次要元素、扩大页边距与区块间距，让留白成为构图结构 |
| `CONTENT_VERTICAL_BALANCE` | warning | 非 `statement` / 封面 / 章节 / 收尾页出现大块空带：① **底部空洞**——内容止于安全区 75% 以内且底部 ≥27% 空置（`details.kind=bottom_empty`）；② **中段断层**——相邻内容之间存在 ≥19% 安全区高度的整条空带（`details.kind=internal_gap`）。阈值按 32 张旗舰范例页校准（范例最大值分别为 25% / 16%） | `svg` | **让页面读成一个整体构图**：底部空洞→主体块垂直居中/下沉锚定，短正文提至 `≥ 24px`，或按风格 DNA 配图/大号序号平衡下半画布；中段断层→收紧标题与正文的节奏间距，把孤立的底部锚点行上移贴近主体，或放大主体内容块填满中段 |
| `ARCHETYPE_DIVERSITY` | warning | 连续 ≥3 页 SVG 版式结构雷同；或 ≥6 页 deck 的去重 `archetype` 少于 `ceil(n/2)` | `storyboard` | 回到 `storyboard.json` 调整节奏：穿插 `statement`、大数字、图文分栏、章节留白页；不要只改 `archetype` 名字却仍画同一种三栏卡片 |
| `FONT_ROLE_MISMATCH` | warning | 当 `style.json` 定义 `type.roles` 时，SVG 使用了未在任何角色 `family`/`fallback` 中声明的字体 | `svg` | **对齐 `style.json` 的 `type.roles`**，替换为风格指定的西文/中文/等宽字体，不要在个别页面临时换字体 |
| `PROGRESS_BAR_DECOR` | warning | 非图表组内出现装饰性“轨道 + 填充”进度条矩形对 | `svg` | **移除纯装饰进度条**；若表达真实数据，请放入命名清晰的图表组（`id="chart"` 或 `id="...-chart"`，不要写 `data-pptx-role="chart"`）并补齐刻度/数值，否则直接用醒目数字呈现 |

### 2.3 如何处理 finding

每条 finding 都必须回答三个问题：

1. **它属于哪一层？** 看 `owning_layer`，不要凭感觉。
2. **它是 error 还是 warning？** error 必须修；warning 必须记录取舍。
3. **修完要重跑哪些下游？** 见第 4 节。

常见错误做法：

- 看到 `TEXT_DENSITY_EXCEEDED` 就把字号从 24 调到 18；
- 看到 `LOW_CONTRAST` 就给文字加描边或阴影；
- 看到 `BOUNDS_OVERLAP` 就给嵌套组加 bounds；
- 看到 `GROUP_ID_MISMATCH` 就改 `animations.json` 的组名，而不是补 SVG 组；
- 看到 `CARD_COUNT` / `NESTED_CARD` / `PILL_TAG_COUNT` / `PROGRESS_BAR_DECOR` 就去改 `style.json` 的 `lint_overrides` 把阈值调高，或把整块 SaaS 仪表盘塞进 `data-pptx-role="decoration"` 来“消警”；
- 看到 `ARCHETYPE_DIVERSITY` 就只改 `storyboard.json` 的 `archetype` 字段名，却不换 SVG 构图。

这些都会把问题藏起来，而不是修好。**正确修法永远是按风格 DNA 改构图、减元素、提字号、留空白。**

### 2.4 warning 的处置

warning 不阻断导出，但必须在 `qa-report.md` 里记录：

- 为什么保留（例如 4 档字号是图表标签的合理需要）；
- 是否影响可读性；
- 谁批准。

不能“有 warning 但报告里不写”。

---

## 3. 第三层：截图与看图

### 3.1 命令

```bash
# 逐页 PNG + 整份 contact sheet
$PY "$SKILL_DIR/scripts/snapshot.py" "$DECK" --contact-sheet --json

# 可选：再用 LibreOffice 渲染导出的 pptx，做真实排版兜底
$PY "$SKILL_DIR/scripts/snapshot.py" "$DECK" \
  --pptx "$DECK/exports/<deck>.pptx" \
  --contact-sheet
```

输出：

```text
<deck>/snapshots/<slide>.png           # 精确 1280×720
<deck>/snapshots/contact_sheet.png     # 最多 3 列，带页名
<deck>/snapshots/pptx/page-01.png ...  # 可选 LibreOffice 兜底
```

Chrome 缺失时：

```bash
export CHROME_BIN="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
```

LibreOffice 未安装时，snapshot 会给出
`LibreOffice not installed; skipped PPTX fallback rendering`，
不影响 SVG 截图；在报告里记为“未做 pptx 兜底”。

### 3.2 看图顺序

1. **先看 contact sheet（整份，25% 缩放）**：节奏、密度、颜色连续性、重复版式；
2. **逐页 100%**：对齐、留白、字号层级、卡片对比度、图片主体；
3. **再看 contact sheet**：修完后整份是否仍然连贯；
4. **可选 pptx 截图**：字体替换、文本重排、图片丢失、备注页。

不要一上来就逐页抠细节；先看整份节奏，否则会“每页都还行，整份很累”。

### 3.3 视觉检查清单

#### A. 对齐轴线

- [ ] 所有左对齐文本共享同一条左边缘（通常是 x=80 或栏起点）；
- [ ] 标题、正文、卡片、图片的边缘落在 12 栏网格上；
- [ ] 同一行的卡片顶边/底边一致；
- [ ] 数字列右对齐，小数点对齐；
- [ ] 页脚/页码不压内容；
- [ ] 光学对齐：圆点、引号、图标看起来“正”，不是数学上正。

#### B. 光学平衡

- [ ] 页面没有“左重右空”或“上重下空”；
- [ ] 大图/大数字的视觉重量与文字区平衡；
- [ ] 留白是有意的，不是内容没排满；
- [ ] 卡片网格的间距一致；
- [ ] 一页只有一个视觉主角；
- [ ] 标题没有孤零零地悬在顶部。

#### C. 文字呼吸

- [ ] 正文没有贴边、顶到底、压到页脚；
- [ ] 标题与正文之间至少 32px；
- [ ] 行高足够，中文不挤；
- [ ] 单行不超过 28 个中文字；
- [ ] 没有孤字/孤行；
- [ ] 没有文字被图片、色块、装饰线切断；
- [ ] 没有为了塞下内容而缩到 16px 以下。

#### D. 卡片/形状上的对比度

- [ ] 卡片内的文字相对**卡片底色**达标，而不是相对页面底色；
- [ ] 深色卡片上的浅字、浅色卡片上的深字真的可读；
- [ ] accent 色块上的文字不是白字压亮色；
- [ ] 半透明遮罩下的文字仍然 ≥4.5:1；
- [ ] 图表标签/轴线在背景上可读；
- [ ] 不用颜色单独编码对错：说“红的是……”时，红的还带斜纹、裂纹、描边、缺口或直接标注。

#### E. 图文关系

- [ ] 图片主体没有被标题/图注/遮罩压住；
- [ ] 图片没有拉伸变形；
- [ ] 同一页多图比例一致；
- [ ] 全幅图的文字区有足够遮罩；
- [ ] 图注在图外，字号 ≥16px；看懂图必需的说明（“一格是一单”）≥22px；
- [ ] 图表没有多余网格线/图例/标签。

#### F. 整份节奏

- [ ] 连续 3 页没有同一 `archetype`；
- [ ] 连续 `dense` 不超过 2 页；
- [ ] 每 4–6 页有章节页/金句页作为呼吸；
- [ ] 颜色/字体/图片风格整份一致；
- [ ] 强调色没有每页乱跳；
- [ ] 页面密度有起伏，不是“满—满—满”；
- [ ] 结尾有明确 CTA，不是“谢谢聆听”。

#### G. 内容与事实

- [ ] 每页只有一个核心判断；
- [ ] 标题与正文说的是同一件事；
- [ ] 数字有来源/口径；
- [ ] 没有占位符、Lorem ipsum、假数据；
- [ ] 没有从旧版残留的内容；
- [ ] 讲者备注与页面一致。

#### H. 导出与兼容

- [ ] pptx 页数与 storyboard 一致；
- [ ] 备注存在且可读；
- [ ] 字体在目标机器可替换（无 macOS 专属字体）；
- [ ] 动画检查表（`visual-review.md` 第 5 节）逐项看过；
- [ ] 封面是满版照片时，没有让页眉线、页码横穿画面；
- [ ] 导出后跑过 `motion_plan.py verify "$DECK"`，切换、Morph 与动画和计划一致；
- [ ] Morph 只在 PowerPoint 365/2019 生效；Keynote/WPS 用户已被告知退化；
- [ ] 没有缺图/坏链接；
- [ ] 文件能在 PowerPoint 中打开且不报修复。

### 3.4 视觉问题的归属

| 看到的问题 | 归属层 | 不要做什么 |
|---|---|---|
| 标题和正文没对齐 | `svg` | 不要改 storyboard 的版式原型 |
| 整页左右失衡 | `svg`（单页）或 `storyboard`（版式选错） | 不要只加一个装饰块“填满” |
| 整份节奏太满 | `storyboard` / `outline` | 不要靠缩小字号解决 |
| 卡片上文字看不清 | `svg`（卡片底色）或 `style`（色板） | 不要给文字加描边 |
| 图片主体被压 | `svg`（图片位置/裁切） | 不要拉伸图片 |
| 动画太花 | `motion` | 不要只改 animations，先改角色 |
| 字体在 Windows 上变了 | `style` / `svg` | 不要写 macOS 字体 |

---

## 4. 最多 2 轮自动修复

### 4.1 规则

- **Round 1**：修所有 `error` + 阻断性视觉问题；
- **Round 2**：只修 Round 1 后仍残留的 `error`/同一视觉问题；
- 每轮只改 `owning_layer` 指向的文件；
- 每轮改完，重跑该层下游检查；
- 2 轮后仍有 error 或阻断性问题：停止自动修复，交给用户决策；
- 不扩大范围，不“顺手重构”无关页面；
- 不修改 `vendor/ppt-master/`，不修改检查器来让报告变绿。

### 4.2 层级修复表

| `owning_layer` | 允许改 | 改完必须重跑 |
|---|---|---|
| `outline` | `outline.md` | G1 确认 → storyboard → authoring-brief → 受影响 SVG → motion → quality → lint → snapshot |
| `style` | `style.json` / 风格预设 | style 校验 → G2（若在 G2 前）→ calibrate → 受影响 SVG 重新上色/重画 → quality → lint → snapshot |
| `storyboard` | `storyboard.json` | storyboard 校验 → authoring-brief → 受影响 SVG → motion_compile → quality → lint → snapshot |
| `svg` | `svg_output/<slide>.svg` | quality-check → verify-alignment → deck_lint → snapshot |
| `motion` | `storyboard.json` 的 motion / 重新生成 `animations.json` | motion_compile → preview_motion → validate-animations → deck_lint |
| 导出问题 | 不改 vendor；回到 `svg`/`motion` 修源文件 | 重新 export → snapshot --pptx（可选） |

### 4.3 修复后必须证明

每轮修复在 `qa-report.md` 记录：

- finding code / slide id / owning_layer；
- 改了哪个文件、哪一段；
- 重跑了哪些命令；
- 结果（error 数、warning 数、截图对比）；
- 是否引入新问题。

“已修复”不算证据，命令输出和截图才算。

---

## 5. `qa-report.md` 模板

把下面模板复制到 `<deck>/qa-report.md`，用实际结果替换占位符。
`deck_lint.py --md` 会生成一个自动摘要骨架，人工补全第 3–6 节。

```markdown
# QA Report — Gate G4

- Deck: `<deck name>`
- Deck path: `<absolute path>`
- Date: `<YYYY-MM-DD>`
- Owner: `<name / agent>`
- Delivery target: `<PowerPoint 365 / Keynote / WPS>`
- Motion language: `<apple / material / claude>`
- Slide count: `<n>`

## 1. Artifacts

| Artifact | Path | Status |
|---|---|---|
| Storyboard | `storyboard.json` | ✅ |
| Authoring brief | `authoring-prompt.md` | ✅ |
| SVG pages | `svg_output/*.svg` | ✅ |
| Animations | `animations.json` | ✅ |
| Export | `exports/<deck>.pptx` | ✅ |
| Snapshots | `snapshots/contact_sheet.png` | ✅ |

## 2. Layer 1 — Technical & SVG contract

| Check | Command | Result | Notes |
|---|---|---|---|
| Environment | `engine.py check-env` | PASS | engine 6.11.0, guard 0 |
| SVG quality (final) | `engine.py quality-check --stage final` | PASS | 0 error / 0 warning |
| Alignment | `engine.py verify-alignment` | PASS | `<n>` slides |
| Animations | `engine.py validate-animations` | PASS | — |
| Attribution guard | `attribution_guard.py` | PASS | exit 0 |

## 3. Layer 2 — Design lint

- Command: `deck_lint.py <deck> --json --md qa-report.md`
- Result: **PASS / FAIL**
- Errors: `<n>`
- Warnings: `<n>`

| Code | Severity | Owning layer | Slide | Resolution |
|---|---|---|---|---|
| `<CODE>` | `<error/warning>` | `<layer>` | `<slide>` | `<fixed / accepted>` |

## 4. Layer 3 — Visual inspection

- Contact sheet: `snapshots/contact_sheet.png`
- Page snapshots: `snapshots/*.png`
- PPTX fallback: `<rendered / skipped: LibreOffice not installed>`

| Area | Result | Notes |
|---|---|---|
| Alignment axes | PASS / FAIL | `<notes>` |
| Optical balance | PASS / FAIL | `<notes>` |
| Text breathing | PASS / FAIL | `<notes>` |
| Contrast over cards/shapes | PASS / FAIL | `<notes>` |
| Image/text relationship | PASS / FAIL | `<notes>` |
| Cross-page rhythm | PASS / FAIL | `<notes>` |
| Content/facts | PASS / FAIL | `<notes>` |
| Export compatibility | PASS / FAIL | `<notes>` |

### Blocking visual issues

1. `<slide id>` — `<issue>` — `<required fix>`
2. …

## 5. Repair rounds

### Round 1

| Finding | Layer | Change | Rerun | Result |
|---|---|---|---|---|
| `<CODE / visual issue>` | `<layer>` | `<file:section>` | `<commands>` | `<fixed / residual>` |

### Round 2

| Finding | Layer | Change | Rerun | Result |
|---|---|---|---|---|
| `<CODE / visual issue>` | `<layer>` | `<file:section>` | `<commands>` | `<fixed / residual>` |

## 6. Residual risks / accepted warnings

- `<warning>` — `<why accepted>` — `<approved by>`
- `<risk>` — `<mitigation>`

## 7. Gate G4 decision

- [ ] Layer 1: 0 error
- [ ] Layer 2: 0 error
- [ ] Layer 3: no blocking visual issue
- [ ] Residual warnings documented
- [ ] User has reviewed the contact sheet / pptx
- [ ] `vendor/ppt-master/` untouched (attribution guard 0)

**Decision: PASS / FAIL**

**Signed off by:** `<name>`  
**Next step:** `<deliver / fix round / user review>`
```

---

## 6. G4 判定

### 6.1 通过

必须同时满足：

- 第一层 0 error；
- 第二层 0 error；
- 第三层没有阻断性视觉问题；
- 所有 warning 已记录取舍；
- `qa-report.md` 完整；
- 用户看过 contact sheet 和 pptx（或明确接受无法在本机播放动画的限制）。

### 6.2 有条件通过

可以接受：

- 少量 warning，且不影响可读性/理解；
- LibreOffice 未安装，未做 pptx 兜底，但 SVG 截图与导出检查通过；
- Keynote/WPS 下 Morph 退化为 fade，且用户已知晓。

不能接受：

- 任何 `error`；
- 文字不可读/被压/溢出；
- bounds 重叠或越界；
- 分组 ID 不匹配导致动画错位；
- 缺页/多页；
- 动画包含禁用效果；
- vendor 被修改。

### 6.3 失败后

1. 按 `owning_layer` 修；
2. 重跑受影响的下游；
3. 最多 2 轮；
4. 仍失败就带着 `qa-report.md`、contact sheet 和具体问题找用户，
   不要继续“自动修到绿”。

---

## 7. 常用命令速查

```bash
# 环境
$PY "$SKILL_DIR/scripts/engine.py" check-env

# 技术层
$PY "$SKILL_DIR/scripts/engine.py" quality-check "$DECK" --stage final --json
$PY "$SKILL_DIR/scripts/engine.py" verify-alignment "$DECK" --json
$PY "$SKILL_DIR/scripts/engine.py" validate-animations "$DECK"

# 设计层
$PY "$SKILL_DIR/scripts/deck_lint.py" "$DECK" --json \
  -o "$DECK/validation/deck_lint.json" --md "$DECK/qa-report.md"

# 看图
$PY "$SKILL_DIR/scripts/snapshot.py" "$DECK" --contact-sheet --json
$PY "$SKILL_DIR/scripts/snapshot.py" "$DECK" \
  --pptx "$DECK/exports/<deck>.pptx" --contact-sheet

# 完整性
$PY "$REPO_ROOT/vendor/ppt-master/scripts/attribution_guard.py"
```

---

## 8. 常见故障

| 现象 | 原因 | 处理 |
|---|---|---|
| `Chrome/Chromium not found` | 未安装或路径不在 PATH | 安装 Chrome，或 `export CHROME_BIN=...` |
| 截图为空白 | SVG 用了外部资源/字体未加载/CSS 隐藏 | 检查 `<image href>` 是否相对可访问；不要在 SVG 里用 `<style>` |
| 截图是 2x | Retina 设备缩放 | snapshot 已加 `--force-device-scale-factor=1`，并会归一化 |
| `LibreOffice not installed` | 本机没装 | 非阻断；记录“未做 pptx 兜底” |
| `GROUP_ID_MISMATCH` | animations 组名与 SVG 不一致 | 补/改 SVG 直接根 `<g id>`，不要只改 animations |
| `BOUNDS_OVERLAP` | 模块 zone 交叠 | 改构图边界；不要给嵌套组加 bounds |
| `LOW_CONTRAST` 但肉眼看还行 | 文字在卡片上，卡片底色才是真实背景 | 按卡片底色改文字/卡片色 |
| `FONT_HIERARCHY_TOO_MANY_SIZES` | 图表标签/注释也算字号 | 合并标签字号，或把图表标签设为 chrome |
| `CONSECUTIVE_ARCHETYPE` | 连续 3 页同版式 | 换版式或插入 `statement`/`section-break` |
| `MOTION_DISCIPLINE` 连续强转场 | Morph/章节切换连用（步骤推入 `advance` 不算） | 插入 fade 页或改成 default |
| `TRANSITION_VARIETY` | 6 页以上全用一种切换，或超过 4 种 | 跑 `motion_plan.py suggest`，按页面关系选；确实都是同一话题就逐页写 `motion.why` |
| `MORPH_MISSING` | 相邻页共用素材或写了 `continuity`，却没有 `morph_to_next` | `motion_plan.py suggest --write` 或手动配对 |
| `CARD_COUNT` / `NESTED_CARD` / `PILL_TAG_COUNT` | 模板化 SaaS 卡片套卡片与胶囊堆砌 | 按风格 DNA 撤掉多余盒子与胶囊，改用开放排版、细线与留白 |
| `KICKER_REPETITION` / `PROGRESS_BAR_DECOR` | 每页全大写英文眉标或装饰进度条 | 删去重复眉标与假进度条；真实数据放进 `...-chart` 图表组 |
| `WHITESPACE_RATIO` / `TEXT_BLOCK_COUNT` | 单页铺满色块或碎文本块过多 | 删减次要块、拆页或去掉满铺底板，留出 ≥35% 留白 |
| 导出成功但动画不对 | animations 与 SVG 组不匹配 | 先 `verify-alignment`，再 `validate-animations` |

---

## 9. 最后的“人眼一问”

把 contact sheet 缩到一屏，问自己：

> 如果这是一份收费的设计交付，我会不会为这一页/这一整份感到尴尬？

如果答案是“会”，即使所有自动检查都是绿的，也不要交付。
G4 的最终标准是**专业观感**，不是报告颜色。
