# `deck-designer` M0 → M6 详细架构与分阶段实施计划

> 本文档为 M0 实测验证后的工程执行权威规范，供主控 Agent 与各阶段 Codex 子任务共享。
> **铁律**：`vendor/ppt-master/`（v6.11.0）为只读引擎目录，**严禁修改、新增或删除其中任何文件**（每次测试必须断言 `vendor/ppt-master/scripts/attribution_guard.py` 退出码为 `0`）。

---

## 1. 全局工程约束与目录契约

```text
pptskill/
├── pyproject.toml                              # Python >= 3.11, pytest 配置
├── .env.example                                # M7 本地生图网关环境变量模板（默认未启用）
├── skill/deck-designer/                        # 可直接软链至 ~/.claude/skills/deck-designer
│   ├── SKILL.md                                # 7 阶段 + 4 道审核关 (G1-G4) 主控编排说明
│   ├── schemas/
│   │   ├── brief.schema.json                   # 访谈产物契约
│   │   ├── style.schema.json                   # 风格选定契约（映射真实 ppt-master id）
│   │   ├── motion.schema.json                  # 动态语言数据文件契约
│   │   └── storyboard.schema.json              # 核心分镜设计稿契约
│   ├── scripts/
│   │   ├── validate.py                         # JSON Schema + 语义一致性校验 CLI/API
│   │   ├── engine.py                           # ppt-master v6.11.0 只读桥接层 CLI/API
│   │   ├── style_samples.py                    # G2：3 个候选风格纯 SVG 样稿生成 + 并排对比 HTML
│   │   ├── motion_compile.py                   # storyboard + 动态语言 → animations.json 编译器
│   │   ├── preview_motion.py                   # G3：真实 SVG + CSS/WAAPI 动画与 Morph 预演 HTML
│   │   ├── deck_lint.py                        # 设计规则检查（节奏、字数、字号层级、对比度、动画纪律）
│   │   └── snapshot.py                         # 无头 Chrome SVG 1280×720 逐页截图 + 拼图总览
│   └── references/
│       ├── interview.md                        # M2：分场景访谈问题库与 brief 推导规则
│       ├── narrative-patterns.md               # M2：6 种叙事弧线、密度节奏与 G1 outline 模板
│       ├── archetypes.md                       # M4：20 种 16:9 版式原型（12 栏网格 + 槽位 + 字数上限）
│       ├── design-rules.md                     # M6：量化排版纪律与反业余清单
│       ├── qa-checklist.md                     # M6：G4 看图自检清单与按归属层修复协议
│       ├── motion/
│       │   ├── README.md                       # 动态语言设计原则与选择指南
│       │   ├── apple.json                      # Apple 动态语言参数
│       │   ├── material.json                   # Material 3 动态语言参数
│       │   └── claude.json                     # Claude 动态语言参数
│       └── style-presets/
│           ├── README.md                       # 风格预设索引与参考图提取规范
│           ├── swiss-minimal.json
│           ├── warm-editorial.json
│           ├── dark-tech.json
│           ├── soft-modern.json
│           ├── photo-magazine.json
│           ├── academic-clarity.json
│           ├── keynote-launch.json
│           └── warm-humanist.json
├── vendor/ppt-master/                          # 只读 v6.11.0（严禁触碰）
├── samples/
│   └── product-launch/                         # 端到端样例输入与标准分镜/SVG 夹具
├── tests/
│   ├── test_schemas_and_validate.py
│   ├── test_engine.py
│   ├── test_motion_compile.py
│   ├── test_style_samples_and_preview.py
│   ├── test_deck_lint_and_snapshot.py
│   └── test_integration_pipeline.py
└── docs/
    ├── blueprint.md
    ├── implementation-design.md
    └── m0-m6-execution-plan.md
```

---

## 2. M0 实测锁定的底层技术契约（所有脚本必须遵守）

1. **Python 运行时**：使用仓库根目录 `.venv/bin/python`（CPython 3.11，已安装 `python-pptx`、`Pillow`、`PyMuPDF`、`lxml`、`jsonschema`、`pytest`、`uharfbuzz`、`skia-pathops`）。脚本内部调用子进程时默认使用 `sys.executable`。
2. **`ppt-master` 真实枚举 ID**：
   - `engine.visual_style` 合法集合（18 个预设 + `"custom"`）：
     `swiss-minimal`, `soft-rounded`, `glassmorphism`, `dark-tech`, `blueprint`, `editorial`, `photo-editorial`, `data-journalism`, `brutalist`, `memphis`, `zine`, `vintage-poster`, `paper-cut`, `sketch-notes`, `ink-notes`, `chalkboard`, `ink-wash`, `pixel-art`, `custom`。
   - `engine.mode` 合法集合（5 个预设 + `"custom"`）：
     `pyramid`, `narrative`, `instructional`, `showcase`, `briefing`, `custom`。
   - 画布 `canvas` 合法集合：
     `ppt169` (`0 0 1280 720`), `ppt43` (`0 0 1024 768`), `wechat`, `xiaohongshu`, `moments`, `story`, `banner`, `a4`（默认 `ppt169`）。
3. **Quick 路线规范 SVG 契约（`--quick-generate --canonical-authoring`）**：
   - 根 `<svg>` 必须带：`xmlns="http://www.w3.org/2000/svg"`、`viewBox="0 0 1280 720"`、`lang="<BCP-47>"`、`data-pptx-page-role="cover|toc|section|content|ending"`、`font-family="<PPT-safe face>"`。严禁出现 `<style>`、`class`、`mask`、`@font-face`、HTML 命名实体（如 `&mdash;`），颜色一律大写 6 位 `#RRGGBB` 或 `none`。
   - **字体可移植性**：SVG 内的 `font-family` 只能写跨平台 PowerPoint 安全字体（最多 1 个西文字体 + 1 个中文字体，如 `"Segoe UI, Microsoft YaHei"`、`"Arial, Microsoft YaHei"`、`"Cambria, SimSun"`、`"Georgia, SimSun"`、`"Consolas, Microsoft YaHei"`、`"Trebuchet MS, Microsoft YaHei"`），不能写 `PingFang SC` 或 `Inter`（否则 `svg_quality_checker.py` 会报目标平台移植性警告/错误；预览网页可在 HTML 容器 CSS 上附加本地字体美观回退）。
   - 背景与装饰：全画布背景 `<rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#......"/>` 作为直接根子元素；纯装饰线条/色块作为直接根原子元素带 `id` 与 `data-pptx-role="decoration"`（若用 `<g>` 包裹则必须声明 `data-pptx-bounds`）。
   - 语义分组：每个内容/动画单元必须是直接根子元素 `<g id="<unit_id>" data-pptx-bounds="x y width height">`，且同一页内普通根 `<g>` 的 `data-pptx-bounds` **严禁重叠超过 1px**。
4. **`animations.json` 编译与时间轴节拍契约**：
   - 顶层结构：`{"version": 1, "defaults": {"transition": {...}, "animation": {"effect": "none", "trigger": "after-previous"}}, "slides": {...}}`。
   - 每页 `groups.<unit_id>` 使用 `{"effects": [row]}` 格式；`decor` 角色（`effect == "none"`）**不写入** `groups`，保持静态。
   - 排序与错开（Stagger）：按 `slide.hierarchy` 顺序为非 `decor` 单元排序（未出现在 `hierarchy` 中的非 `decor` 单元按声明顺序排在后面）。第 1 个动画行使用 `"trigger": "after-previous", "delay": 0.0, "order": 1`（转场后自动启动）；第 `k`（`k >= 2`）个动画行使用 `"trigger": "with-previous", "delay": round((k - 1) * stagger, 3), "order": k`，从而实现 `0.00s → 0.09s → 0.18s` 的平滑重叠入场！
   - `morph_to_next` 编译：支持两种写法：
     - 简写（设计文档 4.3 节原格式）：`"morph_to_next": {"headline": "hero-number"}` —— 在下一页按顺序查找：① `next_slide.morph_in` 中键为 `"hero-number"` 指定的目标组 ID；② 下一页是否存在同名组 `"hero-number"`；③ 下一页是否存在与源组同名的 `"headline"`。若找不到匹配的直接根组 ID（在校验 SVG 或下一页 units 时），抛出明确错误。
     - 显式写法：`"morph_to_next": {"headline": {"key": "hero-number", "to": "hero-metric"}}` —— 直接将源页 `"headline"` 与下一页 `"hero-metric"` 配对为共享键 `"hero-number"`。
   - 目标页生成：`"transition": {"effect": "morph", "duration": <continuity.duration>}` 与 `"morph": {"from": "<prev_slide_id>", "pairs": {"<key>": {"from": "<src_id>", "to": "<dst_id>"}}}`。
   - 软件降级：当 `brief.delivery.software` 不以 `"PowerPoint"` 开头（例如 `"Keynote"`、`"WPS"`、`"Other"`）时，`motion_compile.py` 自动将所有 `morph` 转场降级为 `transition.default`（`fade`），省略 `morph` 配对块，并在编译结果 warnings 中记录降级说明。

---

## 3. 各模块精确接口规范

### 3.1 `schemas/*.schema.json` 与 `scripts/validate.py`（Wave 1）
- `brief.schema.json`：校验 `purpose`, `audience`, `duration_min`, `slide_count` (`min`/`max`), `tone`, `must_keep`, `brand` (`colors`/`fonts`/`logo`), `delivery` (`mode`/`software`), `language`。
- `style.schema.json`：校验 `preset`, `engine` (`visual_style`/`mode`), `palette` (`bg`, `text`, `muted`, `accent`, 可选 `surface`, `border`，均为 `^#[0-9A-F]{6}$`), `type` (`latin`, `cjk`, `scale`, `body_px`, 可选 `mono`, `display`), `shape_language`, `image_direction`, `motion_language` (`apple|material|claude`), `reference_images`。
- `motion.schema.json`：校验 `id`, `name`, `description`, `roles` (`hero`, `secondary`, `supporting`, `decor`), `stagger`, `trigger`, `transition` (`default`, `continuity`, `section`), `rules` (`max_hero_per_slide`, `forbid`, 可选 `max_consecutive_strong_transitions`)。
- `storyboard.schema.json`：校验 `deck`, `canvas`, `language` (可选，默认 `zh-CN`), `motion_language`, `slides[]`（`id`, `role`, `archetype`, `message`, `content`, `hierarchy`, `density`, `images`, `motion.units[]`, `motion.transition`, 可选 `morph_to_next`, `morph_in`, `notes`）。
- `validate.py`：
  - Python API：`validate_data(kind: str, data: dict) -> ValidationResult(ok: bool, errors: list[str], warnings: list[str])`、`validate_file(path: Path, kind: str = "auto") -> ValidationResult`。
  - 附加语义校验：
    - `brief`: `slide_count.max >= slide_count.min`。
    - `style`: `palette.text` 与 `palette.bg` 的 WCAG 对比度若 `< 4.5` 给出 error。
    - `storyboard`: `slides` 的 `id` 唯一且前缀递增；每页 `motion.units` 的 `id` 唯一；`hierarchy` 中引用的动画单元或内容键不为空；`morph_to_next` 不得出现在最后一页。
  - CLI：`python validate.py [auto|brief|style|storyboard|motion] <file_or_dir> [--json]`。

### 3.2 `scripts/engine.py`（Wave 1）
- 自动定位 `vendor/ppt-master`（支持环境变量 `PPT_MASTER_DIR` 或相对仓库路径 `../../../vendor/ppt-master` 或 `~/.claude/skills/ppt-master`）。
- 每次调用引擎前执行 `run_attribution_guard()`，非 0 立即抛出 `EngineIntegrityError`。
- Python API 与 CLI 子命令：
  - `check-env [--json]`：检查 Python 版本、引擎完整性、核心依赖、Chrome 可执行文件位置。
  - `init <deck_dir> [--format ppt169]`：通过临时目录调用 `project_manager.py init` 再移动到精确的 `<deck_dir>`，确保 `<deck_dir>/{sources,svg_output,notes,exports,validation,preview}` 齐全。
  - `ingest <deck_dir> <inputs...> [--no-images] [--json]`：封装 `source_to_md.py` 输出至 `<deck_dir>/sources/`。
  - `calibrate <deck_dir> [--style <style.json>]`：根据 `style.json` 计算标题/正文/注脚字号锚点并调用 `text_measure.py calibrate <deck_dir>`，结果保存至 `<deck_dir>/validation/typography_calibration.txt`。
  - `authoring-brief <deck_dir> [-o <path>]`：读取 `brief.json`、`style.json`、`storyboard.json`，生成供画页执行的精确规范 `<deck_dir>/authoring-prompt.md`（逐页列出文件名、`data-pptx-page-role`、色板、安全字体栈、必须创建的顶层 `<g id>` 清单与 Morph 目标要求）。
  - `verify-alignment <deck_dir> [--json]`：校验 `<deck_dir>/svg_output/*.svg` 是否与 `storyboard.json` 严格对齐（页数、文件名、`viewBox`、`data-pptx-page-role`、所有非静态或 Morph 涉及的 `<g id>` 是否均为直接根 `<g>`）。
  - `sync-notes <deck_dir>`：把 `storyboard.json` 每页 `notes` 汇总写入 `<deck_dir>/notes/total.md`（`# Slide N` + `---` 分隔）并调用 `total_md_split.py <deck_dir>`。
  - `quality-check <deck_dir> [--stage early|final]`：调用 `svg_quality_checker.py <deck_dir> --quick-generate --canonical-authoring --stage <stage> --json`。
  - `validate-animations <deck_dir>`：调用 `animation_config.py validate <deck_dir>`。
  - `export <deck_dir> [-o <output.pptx>] [--with-notes|--no-notes]`：调用 `svg_to_pptx.py <deck_dir> --quick-generate ...` 并返回生成的 `.pptx` 路径。

### 3.3 `references/motion/*.json`、`scripts/motion_compile.py`、`scripts/preview_motion.py`、`scripts/style_samples.py`（Wave 2A）
- `references/motion/{apple,material,claude}.json`：严格符合 `motion.schema.json`，所有效果键均为 `pptx_animations.py --list` 已验证的真实键，且 `accelerate + decelerate <= 1.0`。
- `motion_compile.py`：
  - Python API：`compile_motion(storyboard: dict, motion_lang: dict, *, brief: dict | None = None, style: dict | None = None, svg_dir: Path | None = None) -> CompileResult(animations: dict, warnings: list[str])`。
  - CLI：`python motion_compile.py <deck_dir_or_storyboard> [--motion <id_or_json>] [--brief <brief.json>] [--style <style.json>] [-o <animations.json>] [--validate-engine] [--json]`。
  - 纪律硬校验：单页 `hero` 数量 > `max_hero_per_slide` 报错；`style.motion_language` 与 `storyboard.motion_language` 不一致报错；引用 `forbid` 列表中的效果报错；最后一页带 `morph_to_next` 或下一页找不到配对组报错；连续 >= 3 页强转场（`morph`/`push`/非 `fade` `section`）产生 warning；非 PowerPoint 交付软件自动降级 Morph 为 `fade` 并产生 warning；当目标为含 `svg_output/` 的项目目录（或传 `--validate-engine`）时调用 `engine.validate_animations()` 双重兜底校验。
- `preview_motion.py`（G3 预演页）：
  - CLI：`python preview_motion.py <deck_dir> [-o <preview/index.html>]`。
  - 读取 `svg_output/*.svg`、`animations.json`，可选读取 `storyboard.json` 与 `validation/deck_lint.json`。
  - 生成单文件自包含 HTML（内联全部 SVG 与现代暗色审片台 UI）：支持单页「播放入场动画」「重置」、「全片连播」、相邻 Morph 页「播放 Morph 补间预览」（基于两端 `<g id>` 的 `data-pptx-bounds` / `getBBox()` 计算位移与缩放过渡），右侧展示精确到 `0.01s` 的时间轴明细表（组 ID、效果名、延迟、时长、加减速、Morph `!!key` 配对），底部展示该页版式原型、核心观点、讲者备注与设计规则检查徽章。
- `style_samples.py`（G2 样稿对比页）：
  - CLI：`python style_samples.py <deck_dir> --presets <id1,id2,id3 | style_files...> [--select <choice>]`。
  - 为每个候选风格动态生成 2 张符合 `ppt-master` 规范的纯 SVG 样稿（1 张封面 + 1 张核心内容页，自动读取 `<deck_dir>/outline.md` 或 `brief.json` 的真实标题与要点，体现候选风格的背景色、强调色、字体栈、直角极简细线 / 圆角卡片 / 深色科技框线 / 编辑风衬线分割等形状语言），并拼装生成并排对比网页 `<deck_dir>/style_samples/index.html`；传入 `--select <preset_or_index>` 时将选定候选落盘为 `<deck_dir>/style.json` 并通过 `validate.py` 校验。

### 3.4 `scripts/deck_lint.py` 与 `scripts/snapshot.py`（Wave 2B）
- `deck_lint.py`：
  - Python API：`lint_deck(deck_dir: Path) -> LintReport(ok: bool, findings: list[LintFinding])`，其中 `LintFinding` 包含 `code`, `severity` (`"error"` | `"warning"`), `owning_layer` (`"outline"` | `"style"` | `"storyboard"` | `"svg"` | `"motion"`), `slide_id` (可选), `message`。
  - CLI：`python deck_lint.py <deck_dir> [--json] [-o <validation/deck_lint.json>] [--md <qa-report.md>]`（存在 `error` 时退出码为 `1`，仅有 `warning` 时退出码为 `0`）。
  - 5 类核心规则：
    1. `CONSECUTIVE_ARCHETYPE`（`error`, layer=`storyboard`）：连续 3 页使用相同 `archetype`。
    2. `TEXT_DENSITY_EXCEEDED`（超标 >25% 为 `error`，超标 1%–25% 为 `warning`, layer=`svg`/`outline`）：按页统计 SVG 可见文字折算字数（中文字符按 1，英文单词按 1.5），对照密度上限（`anchor`: 50，`breathing`: 100，`dense`: 180）及标题单行上限（26）。
    3. `FONT_HIERARCHY_TOO_MANY_SIZES`（`error` if >= 5 种字号，`warning` if == 4 种字号, layer=`svg`）：统计单页内容区（排除 `data-pptx-role` 页眉页脚页码装饰）实际使用的不同 `font-size` 档位数，标准上限为 3 级。
    4. `LOW_CONTRAST`（`error`, layer=`style`/`svg`）：计算 WCAG 2.1 对比度，校验 `style.json` 色板（`text` vs `bg` >= 4.5:1，`muted` vs `bg` >= 3.0:1）以及每页 SVG 中每个 `<text>` 填充色相对其所在卡片 `<rect>`（若无卡片则相对页面背景 `<rect>`）的真实对比度（正文字号 < 32px 要求 >= 4.5:1，大字 >= 32px 要求 >= 3.0:1）。
    5. `MOTION_DISCIPLINE` & `GROUP_ID_MISMATCH`（`error`, layer=`motion`/`svg`）：每页 `hero` > 1、使用禁止动画效果、整套混用动态语言、`animations.json` 或 `storyboard.json` 引用的组 ID 在对应 SVG 直接根 `<g id>` 中缺失、或根 `<g>` 的 `data-pptx-bounds` 发生越界/相互重叠 > 1px。
- `snapshot.py`：
  - CLI：`python snapshot.py <deck_dir> [-o <snapshots_dir>] [--contact-sheet] [--json]`。
  - 自动探测本机 Chrome/Chromium（优先环境变量 `CHROME_BIN`，其次 `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`、`google-chrome`、`chromium`）。
  - 为每张 `svg_output/*.svg` 生成零边距 `1280×720` 包装 HTML 并调用无头 Chrome 截图输出 `<snapshots_dir>/<stem>.png`，校验输出图片尺寸为 `1280×720`；开启 `--contact-sheet` 时用 Pillow 生成带页名标注的多列缩略图总览 `<snapshots_dir>/contact_sheet.png` 供 G4 视觉审查整份节奏。若加 `--pptx <file.pptx>` 且本机装有 `soffice` 则额外支持 LibreOffice + PyMuPDF 兜底渲染，未装时清晰提示并保持 SVG 截图正常工作。

### 3.5 规范知识库与 `SKILL.md`（Wave 2C）与全链路集成验收（Wave 3）
- Wave 2C 编写高质量、可直接指导 Claude Code 执行的 `SKILL.md`、全部 `references/*.md` 以及 8 份通过 `validate.py` + WCAG 对比度校验的 `style-presets/*.json`。
- Wave 3 构建 `samples/product-launch/` 样例与 `tests/test_integration_pipeline.py`，串联从 `ingest` → `brief/outline` → `style_samples (G2)` → `storyboard + 6 页真实规范 SVG（含封面、痛点大字、Morph 延续页、三栏对比、架构流程、收尾 CTA）` → `motion_compile` → `preview_motion (G3)` → `deck_lint` → `snapshot` → `engine.py export` → OOXML 深度断言（页数、备注、`<p:timing>`、`!!` Morph 配对、`attribution_guard.py == 0`）。
