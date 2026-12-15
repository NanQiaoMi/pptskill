# deck-designer

> 把文档、笔记或一个主题，做成设计师级、可直接交付的原生 `.pptx`。

`deck-designer` 是一个面向 Claude Code 的演示设计 Skill。它负责访谈、叙事、风格、
分镜、动画编排和终审；读取文档、生成 SVG、写入原生动画与导出 PowerPoint 的“施工”
交给固定版本的 **ppt-master v6.11.0**。

**当前状态：M0–M6 已完成。** 端到端样例、三套动态语言、4 道审核关与全链路集成测试
均已通过；M7（本地生图网关 + 3 份 AI 插图实样）准备进入下一阶段。

---

## 1. 它是什么

- **内容先行**：先确定每页一个观点，再做版式；不把长文硬塞进模板。
- **设计可追溯**：`brief.json` → `outline.md` → `style.json` → `storyboard.json`
  是唯一设计源，页面与动画都从这些文件推导。
- **原生交付**：输出可编辑的 `.pptx`，带讲者备注、原生 `<p:timing>` 动画和
  PowerPoint Morph 配对。
- **可预演、可自检**：G3 在浏览器里看真实 SVG 动画；G4 用无头 Chrome 截图、
  拼接触点表和设计规则报告。
- **引擎只读**：`vendor/ppt-master/` 不修改、不新增、不删除；每次重要导出和测试都
  运行官方完整性检查。

它**不是**模板填充器，也**不是** ppt-master 的分叉版本。设计层与引擎层只通过
`storyboard.json`、`svg_output/*.svg`、`animations.json` 和 `brief.json` 等文件交接。

---

## 2. 架构

```text
用户输入（文档 / 网页 / 主题）
              │
              ▼
┌──────────────────── deck-designer（设计层）────────────────────┐
│ ① ingest → ② brief → ③ outline ──[G1]                        │
│      → ④ style samples ──[G2] → ⑤ storyboard                 │
│      → ⑥ SVG 画页 → ⑥b 动画编译 + 浏览器预演 ──[G3]          │
│      → ⑦ pptx 导出 → ⑦b deck lint + 截图总览 ──[G4]          │
└───────────────┬───────────────────────────────┬────────────────┘
                │ 只通过文件交接                 │
                ▼                               ▼
      storyboard.json / SVG          animations.json
                │                               │
        ┌───────┴───────────────────────────────┴───────┐
        │ ppt-master v6.11.0（vendor，只读）             │
        │ SVG 技术质检 · 动画 OOXML · 原生 .pptx 导出    │
        └────────────────────────────────────────────────┘
```

**只读边界**：`vendor/ppt-master/` 是固定依赖。所有 deck 产物写到用户项目的
`work/<deck>/`；不要把预览、截图或缓存写进 vendor。

---

## 3. 环境准备

### 3.1 前置条件

- Python **3.11**，使用 [uv](https://docs.astral.sh/uv/) 管理虚拟环境
- Chrome 或 Chromium（G4 截图需要；优先读取 `CHROME_BIN`）
- macOS / Linux；Windows 尚未作为主要验收平台
- 可选：LibreOffice（仅用于 `snapshot.py --pptx` 的兜底渲染）

### 3.2 拉取固定引擎、创建虚拟环境并安装依赖

```bash
cd /path/to/pptskill

python3 scripts/fetch_vendor.py
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python --only-binary=:all: \
  -r vendor/ppt-master/requirements.txt pytest jsonschema
```

### 3.3 自检

```bash
.venv/bin/python skill/deck-designer/scripts/engine.py check-env
```

应当看到 Python 版本、引擎版本 `6.11.0`、`Attribution guard: OK`，以及 Chrome 路径。
如果 Chrome 缺失，G4 的逐页截图会不可用，但其余阶段仍可运行。

---

## 4. 安装为 Claude Code Skill

用软链安装，保留 `vendor/` 与 skill 的相对位置：

```bash
mkdir -p ~/.claude/skills
ln -s /abs/path/to/pptskill/skill/deck-designer \
  ~/.claude/skills/deck-designer
```

如果目标已存在，先确认并移除旧链接：

```bash
ls -l ~/.claude/skills/deck-designer
rm ~/.claude/skills/deck-designer   # 仅在确认是旧软链时
```

安装后，在 Claude Code 里说“帮我把这份材料做成 PPT”即可触发。**不要**只复制
`skill/deck-designer` 而丢掉仓库里的 `vendor/ppt-master/`；引擎通过相对路径定位
固定版本。

---

## 5. 7 个阶段 + G1–G4

先设置路径变量：

```bash
export REPO_ROOT="/abs/path/to/pptskill"
export SKILL_DIR="$REPO_ROOT/skill/deck-designer"
export PY="$REPO_ROOT/.venv/bin/python"
export DECK="$PWD/work/flowos-launch"
```

| 阶段 / 门 | 做什么 | 命令 | 关键产出 |
|---|---|---|---|
| 0 | 初始化 | `$PY "$SKILL_DIR/scripts/engine.py" init "$DECK" --format ppt169` | `sources/ svg_output/ notes/ exports/ validation/ preview/` |
| ① | 解析输入 | `$PY "$SKILL_DIR/scripts/engine.py" ingest "$DECK" ./input.md --no-images --json` | `sources/*.md` |
| ② | 访谈 | 写 `brief.json` 后运行 `$PY "$SKILL_DIR/scripts/validate.py" brief "$DECK/brief.json"` | `brief.json` |
| ③ / **G1** | 大纲与内容确认 | 写 `outline.md`；逐页审内容，用户确认后才可继续 | `outline.md` |
| ④ / **G2** | 三选一风格 | `$PY "$SKILL_DIR/scripts/style_samples.py" "$DECK" --presets swiss-minimal,warm-editorial,dark-tech --select swiss-minimal` | `style_samples/index.html`、`style.json` |
| ⑤ | 分镜与校准 | `$PY "$SKILL_DIR/scripts/validate.py" storyboard "$DECK/storyboard.json"`<br>`$PY "$SKILL_DIR/scripts/engine.py" calibrate "$DECK"`<br>`$PY "$SKILL_DIR/scripts/engine.py" authoring-brief "$DECK"` | `storyboard.json`、`validation/typography_calibration.txt`、`authoring-prompt.md` |
| ⑥ | 画页与技术质检 | `$PY "$SKILL_DIR/scripts/engine.py" verify-alignment "$DECK" --json`<br>`$PY "$SKILL_DIR/scripts/engine.py" quality-check "$DECK" --stage final`<br>`$PY "$SKILL_DIR/scripts/engine.py" sync-notes "$DECK"` | `svg_output/*.svg`、`notes/*.md`、`validation/svg_quality_report.json` |
| ⑥b / **G3** | 动画编译与预演 | `$PY "$SKILL_DIR/scripts/motion_compile.py" "$DECK" --brief "$DECK/brief.json" --style "$DECK/style.json" --json`<br>`$PY "$SKILL_DIR/scripts/engine.py" validate-animations "$DECK"`<br>`$PY "$SKILL_DIR/scripts/preview_motion.py" "$DECK"` | `animations.json`、`preview/index.html` |
| ⑦ | 原生导出 | `$PY "$SKILL_DIR/scripts/engine.py" export "$DECK" --with-notes` | `exports/*.pptx` |
| ⑦b / **G4** | 设计规则与看图 | `$PY "$SKILL_DIR/scripts/deck_lint.py" "$DECK" --json -o "$DECK/validation/deck_lint.json" --md "$DECK/qa-report.md"`<br>`$PY "$SKILL_DIR/scripts/snapshot.py" "$DECK" --contact-sheet --json` | `validation/deck_lint.json`、`qa-report.md`、`snapshots/` |

### 四道门

- **G1 内容**：页数、顺序、每页一句话、删改合并；用户确认后才写最终视觉参数。
- **G2 风格**：三份差异明显的纯 SVG 样稿并排比较；确认后才定稿 `style.json`。
- **G3 页面与动画**：看真实 SVG、时间轴、Morph 补间；动画太花/太慢时改
  `storyboard.json` 或动态语言参数，不手改 `animations.json`。
- **G4 终审**：`quality-check`、`deck_lint` 0 error；截图总览无阻断性视觉问题；
  `attribution_guard.py` 退出 0；用户确认。

> `brief.delivery.software` 不是 `PowerPoint...` 时，Morph 会自动降级为所选动态
> 语言的 fade，并在编译 warnings 中记录。这是预期行为，不是导出失败。

---

## 6. 目录结构

```text
pptskill/
├── skill/deck-designer/                 # 可软链到 ~/.claude/skills/
│   ├── SKILL.md                         # 主流程：阶段、审核关、按需加载表
│   ├── schemas/                         # brief/style/storyboard/motion 契约
│   ├── scripts/
│   │   ├── engine.py                    # 只读桥接 ppt-master + 完整性守卫
│   │   ├── validate.py                  # JSON Schema + 语义校验
│   │   ├── style_samples.py             # G2 三份样稿 + 对比页
│   │   ├── motion_compile.py            # 分镜 + 动态语言 → animations.json
│   │   ├── preview_motion.py            # G3 真实 SVG 动画预演
│   │   ├── deck_lint.py                 # 节奏、密度、字号、对比度、动画纪律
│   │   └── snapshot.py                  # 1280×720 截图 + 触点表
│   ├── references/
│   │   ├── interview.md
│   │   ├── narrative-patterns.md
│   │   ├── archetypes.md
│   │   ├── design-rules.md
│   │   ├── qa-checklist.md
│   │   ├── motion/{apple,material,claude}.json
│   │   └── style-presets/*.json
│   └── ...
├── vendor/ppt-master/                   # v6.11.0，只读，禁止修改
├── samples/product-launch/              # 6 页端到端参考样例
│   ├── input-doc.md
│   ├── brief.json
│   ├── outline.md
│   ├── storyboard.json
│   └── svg_output/*.svg
├── tests/                               # 单元测试 + 全链路集成测试
├── docs/
│   ├── blueprint.md
│   ├── implementation-design.md
│   └── m0-m6-execution-plan.md
├── .env.example                         # M7 本地生图网关模板（默认未启用）
└── pyproject.toml
```

一份 deck 的运行时产物：

```text
work/<deck>/
├── brief.json
├── outline.md
├── style.json
├── storyboard.json
├── authoring-prompt.md
├── animations.json
├── svg_output/*.svg
├── notes/*.md
├── exports/*.pptx
├── preview/index.html
├── snapshots/contact_sheet.png
├── validation/deck_lint.json
└── qa-report.md
```

---

## 7. 参考样例

`samples/product-launch/` 是一份 6 页、无图片的 FlowOS 2027 产品发布 deck，覆盖：

- 真实中文 briefing 文档与 `ingest --no-images`；
- 6 页发布会叙事：封面 → 痛点 → 收益翻转 → 三支柱 → 四步迁移 → CTA；
- `02_problem` 的 `11.4 小时` 通过 `focus-hours` Morph 延续到 `03_impact`；
- `swiss-minimal` 规范 SVG（`#FAFAF7` 背景、`#FFFFFF` 卡片、`#E2E2DC` 细线、
  `#111111` 主文字、`#575753` 次文字、`#E4572E` 强调色）；
- apple / material / claude 三套动态语言重编译与 Keynote 降级；
- 备注、`<p:timing>`、Selection Pane 的 `!!focus-hours` 配对；
- `deck_lint` 0 error / 0 warning、6 张 1280×720 截图与触点表。

最小回归命令：

```bash
.venv/bin/pytest -v tests/test_integration_pipeline.py
```

---

## 8. 测试与验收

运行全部测试：

```bash
.venv/bin/pytest -v
```

运行引擎完整性检查：

```bash
.venv/bin/python vendor/ppt-master/scripts/attribution_guard.py
```

**通过标准**：

- 全部测试通过，0 failure；
- 集成测试完整跑通 Stage 0 → ⑦b，并检查 `.pptx` 内部 OOXML；
- `deck_lint` 与 SVG `quality-check` 均为 0 error / 0 warning；
- 6 张快照均为 `(1280, 720)`，触点表存在；
- `attribution_guard.py` 退出码为 `0`。

集成测试会真实调用无头 Chrome，因此本机需要可用的 Chrome/Chromium。

---

## 9. M0–M7 里程碑

| 里程碑 | 内容 | 状态 |
|---|---|---|
| M0 | ppt-master 试跑：Quick 路线、动画配置、Morph、原生导出 | ✅ 完成 |
| M1 | 骨架：vendor 固定版本、uv 环境、`engine.py`、schemas、`SKILL.md` | ✅ 完成 |
| M2 | 内容链路：访谈、叙事模式、大纲、G1 | ✅ 完成 |
| M3 | 风格：8 个预设、G2 三份样稿与并排对比 | ✅ 完成 |
| M4 | 分镜与画页：版式原型、storyboard、SVG 对齐 | ✅ 完成 |
| M5 | 动态语言：apple / material / claude、编译、G3 预演 | ✅ 完成 |
| M6 | 质量闭环：deck lint、截图触点表、G4、全链路集成测试 | ✅ 完成 |
| M7 | 本地生图网关 + 3 份 AI 插图端到端样例 + PowerPoint 365 真机验收 | ⏭ 下一阶段 |

### M7 准备

`.env.example` 已提供本地 OpenAI 兼容生图网关模板，但默认未启用。下一阶段将：

1. 接入本地生图网关并按页生成候选插图；
2. 完成 3 份不同叙事与风格的真实 AI 插图 deck；
3. 在 PowerPoint 365 真机播放，确认 Morph、动画节奏与备注；
4. 继续把 `vendor/ppt-master/` 保持为未修改的只读依赖。

---

## 10. 常见问题

**`export` 报 `requires a passing final SVG quality report`**

先运行 `engine.py quality-check "$DECK" --stage final`。只要 `svg_output/` 改过，
质量报告就会失效；重新质检后再导出。

**截图阶段找不到 Chrome**

安装 Chrome/Chromium，或设置 `CHROME_BIN` 指向可执行文件。没有浏览器时 G4 不能
完成“看图”这一层。

**Keynote / WPS 里没有 Morph**

这是设计预期。编译器只对 `PowerPoint...` 交付保留 Morph，其余软件自动降级为 fade。

**软链后引擎找不到 `vendor/ppt-master`**

确认软链指向仓库内的 `skill/deck-designer`，而不是只复制出来的子目录；也可以设置
`PPT_MASTER_DIR=/abs/path/to/pptskill/vendor/ppt-master`。

**可以修改 `vendor/ppt-master` 吗？**

不可以。发现问题时改 `storyboard.json`、SVG 或 deck-designer 脚本；vendor 升级通过
替换固定版本完成，任何改动都会触发 attribution guard。
