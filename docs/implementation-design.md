# PPT 设计师 Skill：实现设计（路线 1：基于 ppt-master）

> 状态：初稿（2026-12-11）。依据：[blueprint.md](blueprint.md)、ppt-master v6.11.0 的文档与接口、本机环境检查。
> 第 12 节「M0 试跑结论」记录实际跑通情况，第 13 节是需要你确认的问题。

---

## 0. 一句话方案

**我们只做「设计师」这一层，生成 pptx 的「施工」交给 ppt-master。**

- **我们负责**：访谈、内容大纲、风格选择、分镜、三套动态语言、4 道审核关、设计质量规则。
- **ppt-master 负责**：读取各种文档、把页面画成 SVG、做质量检查、导出原生 pptx、写入动画和 Morph、生图。
- 两层之间只通过**文件**交接。我们**不修改 ppt-master 的任何文件**：它有完整性检查（`attribution_guard.py`），而且以后要能直接升级版本。

```
┌──────────────── deck-designer（我们的 skill）────────────────┐
│ ①解析 → ②访谈 → ③大纲[G1] → ④风格[G2] → ⑤分镜              │
│                                   ↓ storyboard.json          │
│        ┌──────────── ppt-master（固定版本）────────────┐      │
│        │ ⑥ 按分镜逐页画 SVG → 质量检查 → 实时预览      │      │
│        └──────────────────────────────────────────────┘      │
│ ⑥b 动态语言编译 → animations.json + 浏览器动画预演 [G3]      │
│        ┌──────────── ppt-master ───────────────────────┐     │
│        │ ⑦ 导出原生 pptx（转场、动画、Morph）            │     │
│        └──────────────────────────────────────────────┘      │
│ ⑦b 设计规则检查 + 看图自检 → qa-report.md [G4]               │
└──────────────────────────────────────────────────────────────┘
```

### 和原蓝图相比的调整

| 项目 | 原蓝图 | 现在 | 原因 |
|---|---|---|---|
| 排版引擎 | 自己用 python-pptx 写约 20 种版式 | 用 ppt-master 的 SVG 页面 → pptx | 对方已积累 2000+ 次提交，有 187 种原生形状、原生图表、母版 |
| 动画 XML | 自己写 `<p:timing>` | 我们只生成 ppt-master 的 `animations.json` | 对方已支持 203 种效果，以及加速/减速、延迟、Morph 配对 |
| G3 审什么 | 线框分镜卡片 | **真实页面 + 浏览器里的动画预演** | SVG 页面本身就能在浏览器里显示，修改成本低，用户看到的就是成品的样子 |
| 渲染自检 | 依赖 LibreOffice | 首选浏览器看 SVG；LibreOffice 只作可选的兜底 | 本机没有 Homebrew 和 LibreOffice |
| Python | 3.9 | uv 管理的 3.11 虚拟环境 | ppt-master 要求 3.10 以上 |

---

## 1. 两层的边界

| 事项 | deck-designer（我们） | ppt-master（引擎） |
|---|---|---|
| 和用户对话、审核关 | ✅ 全部 | ❌ 不用它的 Strategist 和确认界面 |
| 内容结构、每页核心观点 | ✅ outline.md | — |
| 风格选择 | ✅ 我们的风格预设，映射到它的风格 id | 提供 visual-styles 和 modes 作为底料 |
| 版式与构图意图 | ✅ storyboard.json 写清楚每页的「版式原型 + 层级 + 留白」 | 按分镜把页面画成 SVG |
| 文字测量与适配 | — | ✅ `text_measure.py` |
| 动画编排 | ✅ 按动态语言规则编译 | ✅ 写成原生 OOXML 并校验 |
| 质量检查 | ✅ 设计规则（节奏、动画纪律、密度） | ✅ 技术规则（越界、溢出、合法性） |
| 导出 | — | ✅ `svg_to_pptx.py` |

### 怎么驱动 ppt-master：用 Quick 路线，把分镜当作「用户的明确要求」

ppt-master 有两条生成路线：

- **Default 路线**：自带策略师和确认界面，会和我们的 G1、G2 重复，用户要被问两遍。
- **Quick 路线**：不再询问用户，「明确的用户要求一律遵守，未指定的由 agent 自己决定」。

我们选 **Quick**：在调用它之前，用户已经过了 G1 和 G2，storyboard.json 里的每个决定都算「明确要求」。Quick 自己不留设计记录，正好由我们的 storyboard.json 补上，中断后也能接着做。

> ⚠ 需要在 M0 验证：Quick 能不能严格按照一份外部分镜画页面，会不会自作主张改结构。如果不行，备选方案是把 storyboard 转成它 Default 路线的 `design_spec.md` 和 `spec_lock.md`，直接从它的第 6 步开始。

---

## 2. 完整流程与 4 道审核关

| 阶段 | 做什么 | 谁来做 | 产出（`work/<deck>/`） |
|---|---|---|---|
| ① 解析 | 文档或网页转成 Markdown | ppt-master `source_to_md.py` | `sources/*.md` |
| ② 访谈 | 用途、观众、时长、页数、语气、必须保留的内容、品牌限制 | 我们（`references/interview.md`） | `brief.json` |
| ③ 大纲 | 按叙事结构重组内容，每页一个核心观点 | 我们（`references/narrative-patterns.md`） | `outline.md` → **G1：逐页审内容** |
| ④ 风格 | 给 3 个候选，每个画一张封面样稿（先不生图，用纯 SVG），在浏览器里并排比较 | 我们定方向，ppt-master 画样稿 | `style.json` → **G2：选定风格** |
| ⑤ 分镜 | 每页的版式原型、元素层级、图片需求、动画角色、Morph 关系 | 我们 | `storyboard.json` |
| ⑥ 画页 | 按分镜逐页画 SVG，并通过质量检查 | ppt-master Quick | `svg_output/*.svg` |
| ⑥b 动效 | 动态语言 → `animations.json`；生成动画预演页 | 我们（`motion_compile.py`、`preview_motion.py`） | `animations.json`、`preview/index.html` → **G3：审页面和动画** |
| ⑦ 导出 | 生成原生 pptx | ppt-master `svg_to_pptx.py` | `exports/*.pptx` |
| ⑦b 自检 | 设计规则检查 + 逐页截图看图检查，最多自动修 2 轮 | 我们 | `qa-report.md` → **G4：终审** |

**改动从哪一层改**：内容问题回到 outline，风格问题回到 style.json，单页问题只改那一页的 SVG，动画问题只改 storyboard 里的动画角色，然后重新编译。每一层改完，只重做它下游的步骤。

---

## 3. 目录结构

```
pptskill/                               # 我们的仓库（私有）
├── skill/deck-designer/                # 真正安装到 ~/.claude/skills/ 的部分
│   ├── SKILL.md                        # 主流程：阶段、审核关、何时读哪份参考
│   ├── references/
│   │   ├── interview.md                # 按用途分类的访谈问题
│   │   ├── narrative-patterns.md       # SCQA、问题-方案-证据、发布会…
│   │   ├── archetypes.md               # 约 20 种版式原型（给 ppt-master 的构图意图）
│   │   ├── design-rules.md             # 层级、留白、节奏、反业余清单
│   │   ├── style-presets/*.json        # 精选风格 → ppt-master 风格 id + 我们的配色/字体
│   │   ├── motion/{apple,material,claude}.json   # 三套动态语言（数据）
│   │   ├── motion/README.md            # 动画纪律与选择指南
│   │   └── qa-checklist.md
│   ├── scripts/
│   │   ├── engine.py                   # 定位 ppt-master、统一调用它的命令
│   │   ├── validate.py                 # brief/style/storyboard 的 schema 校验
│   │   ├── motion_compile.py           # storyboard + 动态语言 → animations.json
│   │   ├── preview_motion.py           # SVG + animations.json → 浏览器动画预演
│   │   ├── style_samples.py            # G2 样稿对比页
│   │   ├── deck_lint.py                # 设计规则检查（节奏、动画纪律、密度）
│   │   └── snapshot.py                 # 逐页截图，供看图自检
│   └── schemas/{brief,style,storyboard,motion}.schema.json
├── vendor/ppt-master/                  # 固定版本 v6.11.0，只读，不修改
├── tests/                              # 单元测试 + 样例
├── samples/                            # 端到端样例输入
└── docs/
```

运行时的工作目录放在用户当前项目里的 `work/<deck>/`，不放在 skill 目录里。

---

## 4. 关键数据格式

### 4.1 `brief.json`（访谈结果）

```json
{
  "purpose": "product-launch",
  "audience": "外部客户，非技术",
  "duration_min": 15,
  "slide_count": {"min": 12, "max": 16},
  "tone": "沉稳、有信心",
  "must_keep": ["三项核心数据", "客户案例 A"],
  "brand": {"colors": ["#0A0A0A"], "fonts": [], "logo": null},
  "delivery": {"mode": "presenter", "software": "PowerPoint 365"},
  "language": "zh-CN"
}
```

`delivery.software` 决定能不能用 Morph：Keynote 和 WPS 对 Morph 支持不完整，会自动退化成淡入淡出。

### 4.2 `style.json`（G2 选定的风格）

```json
{
  "preset": "swiss-minimal",
  "engine": {"visual_style": "<ppt-master 风格 id>", "mode": "<ppt-master 沟通模式 id>"},
  "palette": {"bg": "#FAFAF7", "text": "#111111", "muted": "#6B6B6B", "accent": "#E4572E"},
  "type": {"latin": "Inter", "cjk": "PingFang SC", "scale": 1.333, "body_px": 24},
  "shape_language": "直角、细线、无阴影",
  "image_direction": "高对比黑白摄影，留出左侧文字区",
  "motion_language": "apple",
  "reference_images": []
}
```

### 4.3 `storyboard.json`（整套设计稿，最核心的文件）

```json
{
  "deck": "launch-2027",
  "canvas": "ppt169",
  "motion_language": "apple",
  "slides": [
    {
      "id": "03_problem",
      "role": "content",
      "archetype": "statement",
      "message": "用户每天在切换工具上浪费 90 分钟",
      "content": {"kicker": "问题", "headline": "每天 90 分钟", "support": "花在 7 个工具之间来回切换"},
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
      "morph_to_next": {"headline": "hero-number"},
      "notes": "停顿两秒，让数字落地"
    }
  ]
}
```

要点：

- **`motion.units` 只写「角色」**（主角 / 次要 / 辅助 / 装饰），不写具体效果和毫秒。具体效果由动态语言决定，换一套语言只需要重新编译。
- `units[].id` 就是 SVG 里最外层 `<g id>` 的名字。ppt-master 画页时必须用这些 id 分组，这一条写进交给它的要求里。
- `morph_to_next` 写明哪些元素要延续到下一页，编译时生成 ppt-master 的 `morph.pairs`。

---

## 5. 动态语言系统（我们最核心的独有价值）

### 5.1 动态语言是一份数据文件

```json
{
  "id": "apple",
  "roles": {
    "hero":       {"effect": "entrance_faded_zoom", "duration": 0.6, "decelerate": 0.9},
    "secondary":  {"effect": "entrance_fade",       "duration": 0.5, "decelerate": 0.8},
    "supporting": {"effect": "entrance_fade",       "duration": 0.4, "decelerate": 0.8},
    "decor":      {"effect": "none"}
  },
  "stagger": 0.09,
  "trigger": "after-previous",
  "transition": {
    "default":    {"effect": "fade",  "duration": 0.5},
    "continuity": {"effect": "morph", "duration": 0.8},
    "section":    {"effect": "fade",  "duration": 0.9}
  },
  "rules": {"max_hero_per_slide": 1, "forbid": ["entrance_bounce", "entrance_spinner", "emphasis_spin"]}
}
```

### 5.2 三套语言的初始参数（实现后在 PowerPoint 里实测再调）

| | Apple | Material 3 | Claude |
|---|---|---|---|
| 主角入场 | `entrance_faded_zoom` 0.6s，强减速 | `entrance_rise_up` 0.4s，加速 0.2 + 减速 0.8 | `entrance_fade` 0.8s，减速 0.6 |
| 次要/辅助 | `entrance_fade` 0.4–0.5s | `entrance_fade` + 小幅上移 0.3s | `entrance_fade` 0.7s |
| 错开间隔 | 0.09s | 0.06s | 0.14s |
| 页间转场 | 有共享元素时用 Morph，否则 fade 0.5s | Morph（容器变形）/ push 0.4s | fade 0.7s |
| 禁止 | 弹跳、旋转、飞入 | 没有目的的装饰动画 | 一切快速或花哨的效果 |

### 5.3 编译规则（`motion_compile.py`）

1. 读 storyboard 和动态语言，按页把每个 unit 的角色换成具体效果行，写进 `animations.json` 的 `slides.<页>.groups.<id>.effects[]`。
2. 顺序按 storyboard 的 `hierarchy`；第一个用 `after-previous`，之后按 stagger 递增 `delay`。
3. `morph_to_next` → 在下一页写 `transition: morph` 和 `morph.pairs`。
4. 检查纪律：每页最多 1 个主角；整份只用一套语言；禁止的效果直接报错；连续 3 页都用强转场时给出警告。
5. 最后调用 ppt-master 的 `animation_config.py validate`，不合法就不交付。

### 5.4 已知限制与对策

| 限制 | 对策 |
|---|---|
| 预设效果的位移距离是固定的，无法精确设成「上移 8–12px」 | 选位移最小的预设（如 fade、faded_zoom）；需要精确位移的地方用 Morph：画两页，让第二页的元素在目标位置 |
| ppt-master 不支持按段落或逐词揭示 | 方案 A（推荐）：画页时把金句拆成几个分组，用错开时间模拟逐词出现；方案 B：导出后由我们补写 `<p:iterate>`，但这属于修改它的产物，要额外校验 |
| Morph 只在 PowerPoint 2019+/365 有效 | `brief.delivery.software` 不是 PowerPoint 时自动改用 fade |
| 本机没有 PowerPoint，动画无法实际播放验证 | 先用浏览器预演看节奏；最终需要你在装有 PowerPoint 的电脑上验收一次（见第 13 节） |

---

## 6. 风格系统

- **风格预设**（`style-presets/*.json`）：首批 8 个，例如瑞士极简、暖色编辑、深色科技、柔和渐变、杂志大图、学术清爽、发布会、温暖人文。每个预设包含：对应的 ppt-master 风格 id、配色、字体、形状语言、图片方向、推荐的动态语言。
- **参考图提取**：用户给参考图时，Claude 看图提取配色、字体气质、密度和留白，写成一份自定义 style.json，结构和预设完全相同。
- **G2 样稿**：3 个候选各画一张封面加一张内容页（纯 SVG，暂不生图），`style_samples.py` 拼成一个对比网页，在浏览器里打开。
- 「仿 Apple / Google / Claude」只学习设计原则和动态节奏，不复制商标、图标或专有字体。

---

## 7. G3：页面与动画预演

`preview_motion.py` 读 `svg_output/` 和 `animations.json`，生成一个本地网页：

- 每页显示真实的 SVG 页面，带「播放」按钮。
- 按 animations.json 的顺序、时长、延迟、缓动，用 CSS 动画模拟入场效果；Morph 用两页之间的补间来近似。
- 旁边列出动画时间轴，例如「0.00s 标题 放大淡入 0.6s → 0.09s 副标题 淡入」。
- 页面底部标出这页的版式原型、核心观点和设计规则检查结果。

这是审核工具，不是交付物。网页预演和 PowerPoint 的实际效果会有差别，最终仍以 PowerPoint 播放为准。

---

## 8. 质量检查（三层）

| 层 | 工具 | 查什么 | 不通过时 |
|---|---|---|---|
| 技术 | ppt-master `svg_quality_checker.py` | 越界、溢出、SVG 合法性、资源是否齐全 | 拦住，不能导出 |
| 设计规则 | 我们的 `deck_lint.py` | 连续 3 页用同一版式、每页字数上限、字号层级不超过 3 级、对比度 ≥ 4.5:1、动画纪律 | 报错或警告，回到对应层修改 |
| 看图 | `snapshot.py` 截图 + Claude 按 `qa-checklist.md` 检查 | 对齐、间距一致性、层级清晰度、图文冲突、整份节奏 | 最多自动修 2 轮，之后交给你看 |

截图方案：首选浏览器打开 SVG 截图（需要一个无头浏览器，见第 13 节）；LibreOffice 是可选兜底，用来检查 pptx 实际排版。

---

## 9. 安装与环境

```text
uv venv --python 3.11 .venv            # ppt-master 需要 3.10+，系统自带的是 3.9
uv pip install --python .venv/bin/python --only-binary=:all: -r vendor/ppt-master/requirements.txt pytest jsonschema
```

> 注：本机为 macOS `x86_64` 且未装 Homebrew/OpenSSL，部分新版本包（如 `cryptography>=49`、`PyMuPDF>=2.0`）已不再提供 `macosx_x86_64` 预编译 wheel；加上 `--only-binary=:all:` 可让 `uv` 自动选取最新可用二进制 wheel（`cryptography 48.0.1`、`pymupdf 1.28.2` 等），几秒内安装完成。

- ppt-master 固定在 v6.11.0，放在 `vendor/` 里。升级时整体替换，再跑一遍端到端样例。
- 生图使用 `.env`：`OPENAI_BASE_URL=http://localhost:8000/v1`，接你的本地网关。本阶段先不启用。
- 字体：默认使用系统自带的苹方和 Helvetica Neue；deck 里写明需要的字体。在 Windows 上打开时会退回微软雅黑，样式会有差异。
- 本机没有 Homebrew，原蓝图里的 `brew install` 不可用。如果需要 LibreOffice，从官网下载 dmg 安装。

---

## 10. 测试策略

| 类型 | 内容 |
|---|---|
| 单元测试 | schema 校验；动态语言编译（给定 storyboard → 期望的 animations.json，做快照比对）；纪律规则（多个主角、禁止效果、语言混用都要报错） |
| 集成测试 | 编译结果通过 ppt-master 的 `animation_config.py validate`；导出的 pptx 能被 python-pptx 重新打开；每页都有 `<p:timing>`，Morph 配对数与 storyboard 一致 |
| 端到端 | 3 份样例（一篇网页文章、一份 PDF 报告、一段纯文字），各用不同的风格和动态语言跑完整流程 |
| 人工验收 | 在 PowerPoint 365 里播放，检查动画节奏和 Morph；在 Keynote 和 WPS 里各打开一次，确认能打开、退化效果可以接受 |

---

## 11. 里程碑

| 里程碑 | 内容 | 验收标准 |
|---|---|---|
| **M0 试跑**（已完成 ✅） | 安装 ppt-master，不生图做一份小 deck，验证 Quick 路线、动画配置、Morph | 能导出 pptx；搞清楚第 1 节的 ⚠ 问题 |
| **M1 骨架**（已完成 ✅） | git 仓库（私有）、vendor 固定版本、uv 环境、engine.py、schemas、SKILL.md 主流程 | 能通过我们的 skill 调起 ppt-master 跑完一份 deck |
| **M2 内容链路**（已完成 ✅） | 访谈、叙事结构、大纲、G1 | 一段文字 → 通过审核的 outline.md |
| **M3 风格**（已完成 ✅） | 8 个风格预设、参考图提取、G2 样稿对比页 | 3 个候选在浏览器里并排显示，选定后生成 style.json |
| **M4 分镜与画页**（已完成 ✅） | archetypes.md、storyboard 生成、交给 ppt-master 按分镜画页 | 页面结构与分镜一致，分组 id 与 units 对齐 |
| **M5 动态语言**（已完成 ✅） | 三套语言、编译器、纪律检查、G3 动画预演页 | 单元测试通过，导出的 pptx 带正确的动画和 Morph |
| **M6 质量闭环**（已完成 ✅） | deck_lint、截图、看图自检、G4 | 能发现并修复预先埋入的典型问题 |
| **M7 生图与样例**（实现完成 ✅，待真机播放验收） | 接入本地 `gpt-image-2` 网关（`image_pipeline.py`）、3 份端到端样例（`product-launch` / `web-article` / `pdf-report`） | 3 份样例全链路集成测试通过；导出 `.pptx` 供 PowerPoint 365 播放验收 |

---

## 12. M0 试跑结论（2026-12-12 实测通过）

已在 `vendor/ppt-master`（v6.11.0，`attribution_guard.py` 校验 `exit 0`）与 `.venv`（CPython 3.11.18）上跑通 3 页无生图完整闭环，逐项结论如下：

1. **第 1 节 ⚠ 核心验证（Quick 路线能否严格服从外部分镜）**：**完全可行，无需回退到 Default 的 `design_spec.md` / `spec_lock.md`。**
   - `Quick Generate` 规范明确规定「明确的用户要求一律遵守」，且底层所有 CLI 工具（`text_measure.py calibrate`、`svg_quality_checker.py --quick-generate --canonical-authoring --stage final --json`、`animation_config.py list-groups|validate`、`total_md_split.py`、`svg_to_pptx.py --quick-generate --with-notes`）均直接对项目目录生效，完全不依赖 `design_spec.md` / `spec_lock.md`。
   - 只要在交给画页步骤的规范中强制约束：根 `<svg>` 声明 `viewBox="0 0 1280 720"`、`lang="<BCP-47>"`、`data-pptx-page-role="<role>"` 与目标安全字体，且每个语义单元使用 `storyboard.slides[].motion.units[].id` 作为顶层 `<g id="...">` 并附带不重叠的 `data-pptx-bounds="x y w h"`，即可 0 error / 0 warning 通过 `--canonical-authoring` 检查并精确对接动画侧车。
2. **`project_manager.py init` 目录命名细节**：
   - `project_manager.py init <name> --dir <base> --format ppt169 --quick-generate` 默认会追加 `_ppt169_<YYYYMMDD>` 后缀；但后续检查器与导出器对目录名无强制要求。因此在 `engine.py init <deck_dir>` 中通过临时目录初始化再归位到精确的 `work/<deck>/` 路径，实测全程畅通。
3. **动态语言参数与时间轴节拍（`animations.json`）**：
   - `ppt-master` 完整支持 `effects[]` 数组、`duration`、`delay`、`accelerate`（0..1）、`decelerate`（0..1）、`trigger`（`after-previous` / `with-previous` / `on-click`）。
   - 注意效果命名：`entrance_faded_zoom`、`entrance_rise_up`、`entrance_fade`、`entrance_float`、`entrance_bounce`、`entrance_spinner`、`emphasis_spin` 均为真实注册键（不存在 `entrance_float_in`）。
   - **错开（stagger）精确编排方式**：若全部用 `after-previous`，后一个元素会等前一个完整播放完才开始；正确编译策略为每页层级第 1 个动画用 `after-previous`（`delay: 0`，转场结束后自动开场），同页后续层级用 `with-previous` 且 `delay = index * stagger`（如 `0.00s → 0.09s → 0.18s`），既自动触发又实现真正的重叠错峰节奏。
4. **确定性 Morph 配对**：
   - 目标页设置 `"transition": {"effect": "morph", "duration": 0.8}` 与 `"morph": {"from": "<上一页stem>", "pairs": {"<共享键>": {"from": "<源g_id>", "to": "<目标g_id>"}}}`，导出后已在 OOXML（`slide2.xml` / `slide3.xml`）实测确认：两端形状自动写入 `!!<共享键>`（如 `!!hero-number`）且转场写入带 `mc:AlternateContent` 兜底的 `p14:morph`。
5. **跨平台字体可移植性约束**：
   - `ppt-master` 默认面向跨平台 PowerPoint 校验字体可移植性：`PingFang SC` / `Helvetica Neue` 属于 macOS 预览别名，不能单独作为导出主字体名；SVG `font-family` 应使用跨平台安全组合（最多 1 个西文字体 + 1 个中文字体，如 `Segoe UI, Microsoft YaHei`、`Cambria, SimSun`、`Consolas, Microsoft YaHei`），浏览器预览页可在外层 CSS 补充苹方/Inter 等本机渲染回退。
6. **无头截图方案验证（`snapshot.py`）**：
   - 本机已安装 `Google Chrome`（`/Applications/Google Chrome.app`），实测通过 `--headless --disable-gpu --hide-scrollbars --window-size=1280,720 --screenshot=...` 包装零边距 HTML 渲染 SVG，单页约 0.4 秒即可稳定输出精确 `1280×720` PNG，无需额外安装 Playwright 浏览器内核或 Homebrew。

---

## 13. 需要你确认的问题（M7 阶段与真机验收前）

M0–M6 核心实现已具备全部确定性结论，以下事项仅在进入 **M7（生图与人工真机验收）** 时需要关注：

1. **PowerPoint 365 真机播放调优**：三套动态语言（`apple` / `material` / `claude`）的参数已按设计规范与 OOXML 行为树校准，M6 完成后建议在装有 PowerPoint 365 的机器上实际播放一次，确认 `decelerate` 与 `stagger` 体感是否需要微调。
2. **M7 本地生图网关模型选择**：本机 `http://localhost:8000/v1` 已在线，进入 M7 接入生图时需确认默认调用的生图模型 ID（如 `gpt-image-2` 系列具体名称）及单页候选张数上限。
