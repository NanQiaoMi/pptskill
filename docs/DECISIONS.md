# 关键架构与工程决策记录（ADR）

> 记录项目中不可轻易推翻的核心取舍（选了什么、排除了什么、为什么），避免后续迭代重复踩坑。

---

## ADR-001：设计层（`deck-designer`）与只读渲染引擎（`ppt-master`）严格分离

- **状态**：已采纳（M0 验证通过）
- **决策**：我们只编写与维护设计层（访谈、叙事、风格、分镜、动态语言编译、预演与设计规则检查），把文档解析、SVG 质检、OOXML `<p:timing>` 写入与 `.pptx` 导出全部交给固定版本的 `ppt-master v6.11.0`。两层之间只通过文件契约（`brief.json`、`style.json`、`storyboard.json`、`svg_output/*.svg`、`animations.json`）交接。
- **排除方案**：自己用 `python-pptx` 从零实现约 20 种排版与原生 `<p:timing>` XML 注入；或直接 fork 并修改 `ppt-master` 源码。
- **理由**：`ppt-master` 已沉淀成熟的 SVG → DrawingML 形状物化、字体排版测量与 203 种动画预设；直接修改其源码会破坏官方 `attribution_guard.py` 完整性校验且阻碍未来版本升级。

## ADR-002：采用 Quick 路线 + 规范 `<g id>` 分组契约，而不走 Default 策略师路线

- **状态**：已采纳（M0 实测验证）
- **决策**：采用 `ppt-master` 的 `--quick-generate --canonical-authoring` 管线，在外部通过 `storyboard.json` 和 `engine.py authoring-brief` 约束每页根 `<svg>` 属性与顶层 `<g id="<unit_id>" data-pptx-bounds="...">` 分组。
- **排除方案**：走 `ppt-master` 的 Default 路线（内置 Strategist 访谈与确认 UI）。
- **理由**：Default 路线会与 `deck-designer` 自己的 G1/G2 访谈审核关重复发问；M0 实测表明 Quick 路线完全服从外部 `storyboard.json` 约束，且 `verify-alignment` 可程序化保证分组 ID 与动画单元一一对齐。

## ADR-003：`vendor/ppt-master`（84 MB）采用固定版本拉取脚本而非直接提交进 Git

- **状态**：已采纳
- **决策**：将 `vendor/ppt-master/` 加入 `.gitignore`，通过 `scripts/fetch_vendor.py`（锁定仓库 `hugohe3/ppt-master`、tag `v6.11.0`、commit `f2f03da8f81bea8eec6ab680809fcf106cb20041`）仅提取 `skills/ppt-master/` 并在落盘前后执行 `attribution_guard.py` 校验；GitHub Actions CI 结合 `actions/cache` 自动拉取与缓存。
- **排除方案**：将 84 MB（含 64 MB 模板资产）直接提交到 Git 仓库历史。
- **理由**：保持主仓库轻量可克隆、PR Diff 干净，同时通过锁定 commit SHA 与完整性守卫确保本机与 CI 使用完全一致、未被篡改的引擎副本。

## ADR-004：G4 看图自检以无头 Chrome SVG 截图为主，LibreOffice 仅作可选兜底

- **状态**：已采纳
- **决策**：`snapshot.py` 首选本机 Chrome / Chromium 无头模式对 `1280×720` 规范 SVG 逐页截图并拼接触点表 `contact_sheet.png`；Linux CI 下自动附加 `--no-sandbox`。仅在用户显式传入 `--pptx` 且存在 `soffice` 时启用 LibreOffice 兜底渲染。
- **排除方案**：强依赖 LibreOffice + poppler 渲染 `.pptx`。
- **理由**：目标运行环境未必预装 LibreOffice；Chrome 在 macOS 与 Ubuntu CI 上均易获取，且能高保真还原 SVG 排版、字体比例与构图。`.pptx` 导出结果另外通过 `python-pptx` 与 OOXML 解析做程序化结构验证，并在 M7 进行 PowerPoint 365 真机播放验收。

## ADR-005：SVG 跨平台安全字体、`with-previous` 错峰编排与 Morph 显式降级

- **状态**：已采纳（M0/M5 实测验证）
- **决策**：
  1. SVG 内 `font-family` 严格限制为跨平台 PowerPoint 安全组合（如 `Segoe UI, Microsoft YaHei`、`Cambria, SimSun`），浏览器预演页外层再补充本机美观字体回退。
  2. 同页动画序列第 1 个单元用 `after-previous`（`delay: 0`），第 `k >= 2` 个单元用 `with-previous` + `delay = (k - 1) * stagger`，实现真正的重叠错峰节奏。
  3. `brief.delivery.software` 不以 `PowerPoint` 开头时，`motion_compile.py` 自动将 `morph` 转场降级为默认 `fade` 并记录 warning。
- **排除方案**：在 SVG 中直接使用 `PingFang SC` / `Inter`；或同页全部使用 `after-previous`（会导致前一个完全播完才播下一个）；或对 Keynote/WPS 强行输出无效 Morph。
- **理由**：保证 `svg_quality_checker.py --canonical-authoring` 零警告通过、实际播放节奏贴合 Apple / Material / Claude 动效设计，且在非 PowerPoint 环境下退化优雅可控。
