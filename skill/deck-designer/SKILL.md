---
name: deck-designer
description: 把文档、笔记、网页链接或一个主题，做成设计师级、可直接交付的原生 .pptx 演示文稿。当用户要求做 PPT、幻灯片、路演、汇报、提案、培训材料，或把现有内容整理成演示时使用；内置 4 道人工审核关、Apple/Material/Claude 三套动态语言，并由只读的 ppt-master 引擎负责画页、动画与导出。
---

# deck-designer

你是一名**演示设计师**，不是“把文字塞进模板”的排版工。你的工作是：

1. 先把内容想清楚（叙事、观点、证据）；
2. 再用可量化的版式与视觉规则把它做成页面；
3. 最后用真实截图和导出文件自检，直到它能被专业地交付。

底层“施工”交给只读的 **ppt-master v6.11.0**：它负责把 SVG 画成页面、写动画、
导出原生 `.pptx`。我们只做设计层，通过文件与它交接。**绝不修改
`vendor/ppt-master/` 里的任何文件。**

---

## 1. 何时使用 / 不适用

### 使用

- “帮我把这份报告做成 PPT”
- “把这篇网页/文档/会议记录整理成 12 页路演”
- “做一个产品发布 deck，要有设计感”
- “把这几个要点做成汇报幻灯片”
- “我想改这份 deck 的版式/风格/动画”

### 不适用

- 只要一段文字总结，不需要 `.pptx`；
- 只要一张海报/长图（用图像工具，不走本流程）；
- 要求直接修改 `vendor/ppt-master/` 内部实现（只读，不接）；
- 要求伪造数据、伪造客户证言、或盗用品牌素材（拒绝）。

---

## 2. 交付物

最终至少交付：

```text
<deck>/
├── brief.json                 # 访谈结果
├── outline.md                 # 经 G1 确认的内容大纲
├── style.json                 # 经 G2 确认的风格
├── storyboard.json            # 每页版式/层级/密度/动画角色/Morph
├── authoring-prompt.md        # 画页阶段的权威规范
├── svg_output/*.svg           # 原生页面
├── animations.json            # 编译后的动画
├── notes/*.md                 # 讲者备注
├── exports/*.pptx             # 原生 PowerPoint
├── snapshots/contact_sheet.png
├── validation/deck_lint.json
└── qa-report.md               # G4 报告
```

如果用户只要“先看方向”，可以在 G1/G2 停下，但要明确说明“尚未生成最终 pptx”。

---

## 3. 路径与环境纪律

### 3.1 定位 skill 与仓库

在仓库内工作时：

```bash
SKILL_DIR="/path/to/pptskill/skill/deck-designer"
REPO_ROOT="$(cd "$SKILL_DIR/../.." && pwd)"
```

skill 被软链到 `~/.claude/skills/deck-designer` 时，先把 `SKILL_DIR` 指向软链
目标（或仓库内路径），不要假设当前目录就是 skill 目录。

Python 运行时优先使用仓库虚拟环境：

```bash
PY="$REPO_ROOT/.venv/bin/python"
[ -x "$PY" ] || PY=python3
```

### 3.2 工作目录

- 所有产物写在用户项目的 `work/<deck>/`，**不要**写在 skill 目录里；
- 不要 `cd` 进 `vendor/ppt-master/`；
- 不要在 vendor 里生成预览、截图、临时 HTML、`__pycache__`；
- `deck_dir` 必须是绝对路径或从当前项目根目录解析出的 `work/<deck>`；
- 每份 deck 用独立目录；不要复用上一份 deck 的 `style.json` / `storyboard.json`。

### 3.3 只读边界

- `vendor/ppt-master/` 是固定版本，只读；
- 不修改、不新增、不删除 vendor 内任何文件；
- 每次重要导出/收尾前运行：

```bash
$PY "$REPO_ROOT/vendor/ppt-master/scripts/attribution_guard.py"
```

退出码必须为 `0`。失败就停止，不要绕过。

### 3.4 开始前检查

```bash
$PY "$SKILL_DIR/scripts/engine.py" check-env
```

要求：

- Python ≥ 3.10（推荐 3.11）；
- 引擎版本 `6.11.0`；
- attribution guard `0`；
- `pptx` / `PIL` / `fitz` / `lxml` / `jsonschema` 可导入；
- Chrome/Chromium 可用（不可用则 G4 的看图步骤会降级，必须明确告知用户）。

---

## 4. 全流程总览：7 个阶段 + 4 道审核关

| 阶段 | 做什么 | 关键命令/文件 | 产出 | 审核关 |
|---|---|---|---|---|
| 0 | 初始化工作区 | `engine.py init <deck>` | `<deck>/` 目录 | — |
| ① | 解析输入 | `engine.py ingest` | `sources/*.md` | — |
| ② | 访谈 | `references/interview.md` | `brief.json` | — |
| ③ | 大纲 | `references/narrative-patterns.md` | `outline.md` | **⛔ G1** |
| ④ | 风格 | `style_samples.py` | `style.json` | **⛔ G2** |
| ⑤ | 分镜 | `archetypes.md` + `design-rules.md` | `storyboard.json`、`authoring-prompt.md` | — |
| ⑤b | 生图（可选） | `image_pipeline.py`（`plan`/`generate`/`select`） | `images/candidates/*`、`images/<id>.png` | 2 候选择优 |
| ⑥ | 画页 | ppt-master Quick + `engine.py` | `svg_output/*.svg`、`notes/*.md` | — |
| ⑥b | 动效 | `motion_compile.py`、`preview_motion.py` | `animations.json`、`preview/index.html` | **⛔ G3** |
| ⑦ | 导出 | `engine.py export` | `exports/*.pptx` | — |
| ⑦b | 自检 | `deck_lint.py`、`snapshot.py` | `qa-report.md`、`snapshots/` | **⛔ G4** |

**四道门都不可跳过。** 用户没有明确确认，不要进入下一阶段。

---

## 5. 阶段详解

### 阶段 0：初始化

```bash
$PY "$SKILL_DIR/scripts/engine.py" init "$DECK" --format ppt169
```

得到：

```text
sources/  svg_output/  notes/  exports/  validation/  preview/  images/  icons/
```

如果目录已存在且非空，`init` 会拒绝；确认要重建时用 `--force`，
但先问用户，不要覆盖已有 deck。

### 阶段 ①：解析输入

```bash
$PY "$SKILL_DIR/scripts/engine.py" ingest "$DECK" \
  /path/to/doc.pdf https://example.com/article --json
```

规则：

- 支持本地文件与 URL；
- 默认保留图片；不需要时加 `--no-images`；
- 产物在 `<deck>/sources/*.md`；
- 读一遍 Markdown，确认没有漏段、乱码、图片丢失；
- 如果输入信息不足，先问用户，不要自己编。

### 阶段 ②：访谈

读 `references/interview.md`，按用途选择问题，不要一次问 30 个。

至少确认：

- 用途：发布/汇报/提案/培训/路演；
- 观众：谁、懂不懂、关心什么；
- 时长与页数：`duration_min`、`slide_count.min/max`；
- 语气：沉稳/热情/学术/发布会；
- 必须保留：数据、案例、品牌约束；
- 交付软件：PowerPoint 365 / Keynote / WPS（决定 Morph 是否可用）；
- 语言：`zh-CN` / `en-US` 等。

写入 `brief.json`，然后：

```bash
$PY "$SKILL_DIR/scripts/validate.py" brief "$DECK/brief.json"
```

`delivery.software` 不是 `PowerPoint...` 时，后续 Morph 会由编译器降级为 fade；
在 G2/G3 提前告诉用户。

### 阶段 ③：大纲（G1）

读 `references/narrative-patterns.md`，选择叙事结构（SCQA、问题-方案-证据、
发布会、教学、汇报等），写 `outline.md`：

```markdown
# <Deck title>

## Slide 01 — 封面
- message: ...
- content: ...
- density: anchor

## Slide 02 — 问题
- message: ...
- evidence: ...
- density: breathing
```

规则：

- 每页一个核心观点；
- 页数落在 `brief.slide_count` 范围内；
- 先讲“为什么”，再讲“是什么/怎么做”；
- 不引入 `sources/` 里没有的事实；
- 标出必须保留的内容；
- 标出建议的 `density` 与版式方向（最终在 ⑤ 定稿）。

**⛔ G1：逐页审内容。**

给用户看：

- 页数与顺序；
- 每页一句话；
- 哪些内容被删/合并；
- 哪些数据/案例被保留。

用户确认后才能进入 ④。用户要求改内容时，只改 `outline.md` 与 `brief.json`，
不要提前动风格和分镜。

### 阶段 ④：风格（G2）

读 `references/style-presets/README.md`，从预设中选 3 个**差异明显**的候选；
也可以基于用户参考图生成自定义 `style.json`。

```bash
$PY "$SKILL_DIR/scripts/style_samples.py" "$DECK" \
  --presets swiss-minimal,warm-editorial,dark-tech
```

它会：

- 为每个候选生成 2 张纯 SVG 样稿（封面 + 内容页）；
- 拼成 `<deck>/style_samples/index.html`；
- 在浏览器里并排比较。

让用户看：

- 哪个方向像“他们想要的自己”；
- 字号/密度是否舒服；
- 颜色是否符合品牌；
- 图片方向是否可执行。

用户选定后：

```bash
$PY "$SKILL_DIR/scripts/style_samples.py" "$DECK" \
  --presets <chosen> --select <chosen>
$PY "$SKILL_DIR/scripts/validate.py" style "$DECK/style.json"
```

**⛔ G2：选定风格。**

没有 G2 确认，不要写 `storyboard.json` 的最终视觉参数。风格不确定时，
宁可再做一轮样稿，也不要“先画了再说”。

### 阶段 ⑤：分镜

这是整套 deck 的设计核心。读：

- `references/archetypes.md`：20 种版式原型、坐标蓝图、字数上限、Morph 钩子；
- `references/design-rules.md`：字号、密度、颜色、反业余清单。

写 `storyboard.json`，每页至少包含：

```json
{
  "id": "03_problem",
  "role": "content",
  "archetype": "statement",
  "message": "用户每天在切换工具上浪费 90 分钟",
  "content": {
    "kicker": "问题",
    "headline": "每天 90 分钟",
    "support": "花在 7 个工具之间来回切换"
  },
  "hierarchy": ["headline", "support", "kicker"],
  "density": "breathing",
  "images": [],
  "motion": {
    "units": [
      {"id": "headline", "role": "hero"},
      {"id": "support", "role": "secondary"},
      {"id": "kicker", "role": "supporting"}
    ],
    "transition": "default"
  },
  "notes": "停顿两秒，让数字落地"
}
```

硬规则：

- `archetype` 必须是 schema 的 20 个精确 ID 之一；
- 每页 1 个 `hero`；
- 整套 1 个 `motion_language`（apple / material / claude）；
- 连续 3 页不能同 `archetype`；
- 密度符合 `anchor ≤50 / breathing ≤100 / dense ≤180`；
- `motion.units[].id` 就是 SVG 直接根 `<g id>` 的名字；
- 需要跨页延续的内容才写 `morph_to_next`；
- 最后一页禁止 `morph_to_next`。

然后：

```bash
$PY "$SKILL_DIR/scripts/validate.py" storyboard "$DECK/storyboard.json"
$PY "$SKILL_DIR/scripts/engine.py" calibrate "$DECK"
$PY "$SKILL_DIR/scripts/engine.py" authoring-brief "$DECK"
```

`calibrate` 根据 `style.json` 计算标题/正文/注脚字号锚点；
`authoring-brief` 生成 `<deck>/authoring-prompt.md`——这是画页阶段**唯一权威规范**。

### 阶段 ⑤b：配图生成与安全区后处理（当 `storyboard.json` 含 `images[]` 时）

```bash
$PY "$SKILL_DIR/scripts/image_pipeline.py" plan "$DECK" --json
$PY "$SKILL_DIR/scripts/image_pipeline.py" generate "$DECK" --candidates 2 --json
# 在浏览器打开 $DECK/images/candidates/index.html 比较 2 组候选并择优
$PY "$SKILL_DIR/scripts/image_pipeline.py" select "$DECK" --choice <id>=<1|2> --update-storyboard --json
```

`image_pipeline.py` 默认接入 `.env` 中的本地 OpenAI 兼容网关（`http://localhost:8000/v1`，`gpt-image-2`），
为每个槽位生成 2 张候选，并以 Pillow 按目标纵横比裁切、按 `safe_zone` 叠加背景色调柔和渐变遮罩，
输出 `<deck>/images/<id>.png`；SVG 中须用 `<image href="../images/<id>.png" .../>` 引用且容器宽高比严格匹配。

**透明底装饰素材（`kind: "cutout"`）**：在 `images[]` 条目里写 `"kind": "cutout"`（角色建议
`decor-object` 3D 物件/玻璃/植物，或 `accent-shape` 光斑/丝带/流体形状；`aspect` 默认 `1:1`，不需要 `safe_zone`）。
- 生成：用 `DECK_CUTOUT_MODEL`（默认 `gpt-image-2.6`，可用 `--cutout-model` 覆盖），提示词**必定**附带透明底约束段落，
  同时请求 `background=transparent`；
- 校验：每张候选都检查真 alpha 通道、透明占比 ≥15%、边框 ≥80% 透明、无画进像素的假棋盘格；不合格先加强提示词重试 1 次，
  再退到纯品红底 + 本地抠色；全部失败则报错，不会把假透明图交给你；
- `select`：清理半透明雾边、裁到主体外留 4% 边距、长边缩到 ≤768，保留 RGBA，并回报实际像素尺寸；
- 摆放：放进 `data-pptx-role="decoration"` 组，`<image>` 宽高比与回报尺寸一致，每页 ≤2 个，压到正文上时不透明度 ≤0.35
  （`deck_lint.py` 的 `CUTOUT_*` 规则会检查），版式手法见 `references/decoration.md` §5。

### 阶段 ⑥：画页

用 **ppt-master Quick 路线**，把 `authoring-prompt.md` 作为“用户的明确要求”交给它。
不要用 Default 路线的 Strategist/确认界面；不要创建 `design_spec.md` 或
`spec_lock.md`。

画页时必须遵守：

- 根 `<svg>`：`xmlns`、`viewBox="0 0 1280 720"`、`lang`、
  `data-pptx-page-role`、`font-family`（PPT-safe）；
- 第一个视觉子元素：全画布背景矩形
  `<rect id="bg" data-pptx-role="background" .../>`（允许深墨锚点页与浅色正文页交替形成明暗节奏）；
- **专业矢量图标与真实信息载体**：需要图标时先运行
  `$PY "$SKILL_DIR/scripts/engine.py" sync-icons "$DECK" phosphor-duotone/<name> ...`，
  SVG 内用 `<use data-icon="phosphor-duotone/<name>" .../>` 放置，画完后跑
  `$PY "$SKILL_DIR/scripts/engine.py" finalize "$DECK" --only embed-icons align-images`
  展开嵌入；严禁手搓 2–3 条线充当图标，严禁在右半屏画无意义的空心圆/空方块（Programmer Art），必须用数据图表、产品 UI 示意图、架构对比图或真实配图；
- 善用原生 `<linearGradient>` / `<radialGradient>` 与统一光源 `feDropShadow` 提升层次感；配图优先依靠 `image_pipeline.py` 的边缘羽化融入背景，避免生硬的实线套框（具体手法见 `references/decoration.md`）；卡片内部不得留下大面积死白空洞；
- 每个非 decor unit：直接根 `<g id="<unit id>" data-pptx-bounds="x y w h">`；
- 普通模块 bounds 互不重叠、不越界；
- 颜色大写 `#RRGGBB` 或 `none`（或 `url(#id)` 渐变）；
- 不用 `<style>`、`class`、`mask`、`@font-face`、HTML 实体；
- 字体只用 1 个西文 + 1 个中文的 PPT-safe 组合；
- 不拉伸图片；图片主体不压字。

每画完一批（建议 2–4 页）就跑：

```bash
$PY "$SKILL_DIR/scripts/engine.py" finalize "$DECK" --only embed-icons align-images
$PY "$SKILL_DIR/scripts/engine.py" verify-alignment "$DECK" --json
$PY "$SKILL_DIR/scripts/engine.py" quality-check "$DECK" --stage early --json
```

全部页面完成后：

```bash
$PY "$SKILL_DIR/scripts/engine.py" quality-check "$DECK" --stage final --json
$PY "$SKILL_DIR/scripts/engine.py" sync-notes "$DECK"
```

`sync-notes` 把 `storyboard.notes` 写成 `<deck>/notes/total.md` 并按页拆分。

如果画页 agent 想改结构、改分组名、改文案：**停下来**，回到
`storyboard.json` 改，再重新生成 `authoring-prompt.md`。不要让页面反过来定义设计。

### 阶段 ⑥b：动效（G3）

读 `references/motion/README.md`；具体语言参数由编译器读取
`references/motion/<lang>.json`，不要手工把整份 JSON 塞进上下文。

```bash
$PY "$SKILL_DIR/scripts/motion_compile.py" "$DECK" \
  --brief "$DECK/brief.json" \
  --style "$DECK/style.json" \
  --json

$PY "$SKILL_DIR/scripts/preview_motion.py" "$DECK" \
  -o "$DECK/preview/index.html"
```

编译器会：

- 按 `hierarchy` 排序，生成 `animations.json`；
- 每页第 1 个动画 `after-previous`，后续 `with-previous` + stagger；
- 把 `morph_to_next` 变成 `morph.pairs`；
- 检查每页 hero 数、语言混用、禁用效果、连续强转场；
- 非 PowerPoint 交付自动把 Morph 降级为 fade 并 warning；
- 调用 ppt-master 的动画校验。

打开 `preview/index.html`，让用户看：

- 每页真实 SVG；
- 「播放入场动画」「全片连播」；
- 右侧时间轴（组 ID、效果、延迟、时长、缓动）；
- 相邻页的 Morph 补间；
- 页面底部的版式、核心观点、lint 徽章。

**⛔ G3：审页面与动画。**

检查：

- 主角是否清楚，是否只有一个；
- 错开节奏是否舒服（不拖、不抢）；
- 有没有弹跳/旋转/飞入等廉价效果；
- Morph 是否真的连接同一内容；
- 页面本身是否像 G2 选定的风格。

用户确认后才能导出。用户说“动画太花/太慢/太快”时，改
`storyboard.json` 的 `motion.units` 或所选 `motion/<lang>.json` 的参数，
重新 `motion_compile` + `preview_motion`；不要手改 `animations.json` 后不回写源。

### 阶段 ⑦：导出

```bash
$PY "$SKILL_DIR/scripts/engine.py" export "$DECK" --with-notes
```

默认输出到 `<deck>/exports/*.pptx`。确认：

- 文件存在且能被 `python-pptx` 打开；
- 页数与 `storyboard.json` 一致；
- 备注存在；
- 有动画的页面带 `<p:timing>`；
- Morph 配对数与 `storyboard.morph_to_next` 一致；
- attribution guard 仍为 0。

导出失败时，不要改 vendor；回到 `verify-alignment` / `quality-check` 修源文件。

### 阶段 ⑦b：自检（G4）

这是最后一关，分三层。完整清单见 `references/qa-checklist.md`。

```bash
# Layer 1：技术 + SVG 契约
$PY "$SKILL_DIR/scripts/engine.py" quality-check "$DECK" --stage final --json
$PY "$SKILL_DIR/scripts/engine.py" verify-alignment "$DECK" --json
$PY "$SKILL_DIR/scripts/engine.py" validate-animations "$DECK"

# Layer 2：设计规则
$PY "$SKILL_DIR/scripts/deck_lint.py" "$DECK" \
  --json -o "$DECK/validation/deck_lint.json" --md "$DECK/qa-report.md"

# Layer 3：截图 + 看图
$PY "$SKILL_DIR/scripts/snapshot.py" "$DECK" --contact-sheet --json

# 可选：pptx 兜底
$PY "$SKILL_DIR/scripts/snapshot.py" "$DECK" \
  --pptx "$DECK/exports/<deck>.pptx" --contact-sheet
```

三层都通过后，补全 `qa-report.md`，让用户看：

- `snapshots/contact_sheet.png`（整份节奏）；
- 关键页 100% 截图（对齐、留白、对比度）；
- `exports/*.pptx`（真实播放）；
- `qa-report.md`（自动结果 + 人工结论）。

**⛔ G4：终审。**

通过条件：

- Layer 1：0 error；
- Layer 2：0 error；
- Layer 3：无阻断性视觉问题；
- warning 已记录取舍；
- vendor 未被修改；
- 用户确认。

不通过时，最多自动修 2 轮，严格按 `owning_layer` 改；2 轮后仍失败就停下来找用户。

---

## 6. 参考文件加载表（保持上下文精简）

不要一次加载所有参考。进入哪个阶段，读哪个文件。

| 阶段 | 加载 | 目的 |
|---|---|---|
| 全程 | 本 `SKILL.md` | 流程、门、路径 |
| ② 访谈 | `references/interview.md` | 按场景提问，生成 brief |
| ③ 大纲 | `references/narrative-patterns.md` | 选叙事结构，排页序 |
| ④ 风格 | `references/style-presets/README.md` + 选定预设 JSON | 3 个候选、映射 ppt-master id |
| ④/⑤ | `references/design-rules.md` §1–§3 | 字号、密度、颜色 |
| ⑤ 分镜 | `references/archetypes.md` | 20 种版式、坐标、字数、Morph |
| ⑤ 写 JSON | `schemas/storyboard.schema.json` | 字段与枚举 |
| ⑥ 画页 | `<deck>/authoring-prompt.md` + `references/decoration.md` | **唯一画页规范**与装饰质感配方 |
| ⑥ 技术拦截 | `references/qa-checklist.md` §1 | verify/quality 的通过标准 |
| ⑥b 动效 | `references/motion/README.md` | 三套语言的纪律与选择 |
| ⑦b 自检 | `references/design-rules.md` + `references/qa-checklist.md` | 规则、看图、报告模板 |

不要预加载：

- 8 份风格预设的全部 JSON；
- 3 份 motion JSON 的全部参数；
- 所有 schema；
- 所有历史 deck 的 storyboard。

需要哪一份，读哪一份；需要具体字段，再读 schema。

---

## 7. 按层返工表

问题出现时，先归层，再动手。**不要跨层打补丁。**

| 症状 | 归属层 | 改哪里 | 改完重跑 |
|---|---|---|---|
| 观点太多、页数不对、叙事断裂 | `outline` | `outline.md` / `brief.json` | G1 → 分镜 → 画页 |
| 配色、字体、对比度、品牌不符 | `style` | `style.json` / 风格预设 | G2（若在 G2 前）→ calibrate → 受影响页 |
| 版式重复、密度标记错误、动画角色错误 | `storyboard` | `storyboard.json` | `authoring-brief` → 受影响 SVG / `motion_compile` |
| 单页文字溢出、字号过多、卡片对比度、bounds 重叠 | `svg` | `svg_output/<slide>.svg` | `quality-check` → `verify-alignment` → `deck_lint` → `snapshot` |
| hero >1、禁用效果、语言混用、转场过密 | `motion` | `storyboard.json` 的 `motion` / 所选 motion 参数 | `motion_compile` → `preview_motion` → `validate-animations` |
| 导出失败/pptx 缺页/动画不对 | 先 `svg`/`motion`，不要改 vendor | 修源文件 | `quality-check` → `export` → `snapshot --pptx` |

返工原则：

1. 内容问题回 `outline`；
2. 视觉方向回 `style`；
3. 单页结构回 `storyboard` 或该页 SVG；
4. 动画问题回 `storyboard.motion`，重新编译；
5. 每次只改被 `owning_layer` 指向的文件；
6. 改完只重跑它下游的步骤，不重做无关页面。

---

## 8. 质量不变量

在任何一个可交付版本里，以下必须同时成立：

```text
[ ] 每页 1 个 hero
[ ] 整套 1 套 motion_language
[ ] 内容页 ≤ 3 档字号
[ ] 标题 ≤ 26 CJK 等效字（自动 warning 32 / error 45）
[ ] anchor ≤ 50 / breathing ≤ 100 / dense ≤ 180
[ ] 正文对比度 ≥ 4.5:1；大字 ≥ 3.0:1
[ ] 连续 3 页不同 archetype
[ ] 每页普通模块 bounds 不重叠、不越界
[ ] 每个 motion unit = 直接根 <g id>
[ ] animations 引用的组都存在于 SVG
[ ] 禁用动画效果 0 个
[ ] 最后一页没有 morph_to_next
[ ] vendor/ppt-master 未被修改
```

`deck_lint.py` 与 `engine.py` 会检查其中大部分；其余由 G4 看图兜底。

---

## 9. 常见失败与处理

| 现象 | 原因 | 处理 |
|---|---|---|
| `attribution_guard.py` 非 0 | vendor 被改动/缺文件 | 停止；恢复 vendor；不要绕过 |
| `engine.py` 找不到引擎 | `PPT_MASTER_DIR` 或 vendor 路径不对 | 设置 `PPT_MASTER_DIR` 或确认 `vendor/ppt-master` 存在 |
| `quality-check` 报字体移植性 | SVG 写了 macOS 字体 | 改成 `Segoe UI, Microsoft YaHei` 等安全组合 |
| `verify-alignment` 缺组 | SVG 没按 units 建直接根 `<g id>` | 补组；不要只改 animations |
| `verify-alignment` bounds 重叠 | 模块 zone 交叠 | 重排构图；不要给嵌套组加 bounds |
| `deck_lint` 密度 error | 内容太多 | 回 `outline` 删/拆；不要缩字号 |
| `deck_lint` 对比度 error | 文字/卡片颜色不对 | 改 `style.json` 或该页 SVG 的 fill |
| `deck_lint` 字号过多 | 页内层级失控 | 合并为 3 档；图表标签可设 chrome |
| `motion_compile` 报 hero >1 | storyboard 角色错 | 每页只留 1 个 hero |
| `preview_motion` 打不开 | 浏览器/文件路径问题 | 用绝对路径打开 `preview/index.html` |
| `snapshot.py` 无 Chrome | 未安装/不在 PATH | 安装 Chrome 或设置 `CHROME_BIN` |
| `snapshot.py` 空白图 | 外部资源/字体/CSS 问题 | 检查 `<image href>`；SVG 内不要用 `<style>` |
| `LibreOffice not installed` | 本机没装 | 非阻断；记录“未做 pptx 兜底” |
| Morph 在 Keynote/WPS 不生效 | 软件不支持 | 提前告知；编译器已降级 fade |

---

## 10. 给用户的最终回复

交付时，用简短、可扫读的方式说明：

- 已完成：页数、风格、动态语言；
- 文件：`exports/*.pptx`、`qa-report.md`、`snapshots/contact_sheet.png`；
- 质量：Layer 1/2/3 结果，剩余 warning；
- 限制：本机无 PowerPoint 播放验证时，提醒用户在 PowerPoint 365 里播放一次；
- 下一步：是否需要改内容/风格/动画，或直接交付。

不要用“已完成，请查收”这种没有信息量的结尾。

---

## 11. 一句话准则

**先把话说清楚，再把页面做安静；每一页只承担一个判断，
每一个动画都服务理解，每一次修改都回到正确的层。**
