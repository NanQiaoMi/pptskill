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

## ADR-006：OFL 字体子集嵌入（EOT 2.2）+ 导出后 `<a:ea>`/`theme1.xml` 回写 + 随包兜底

- **状态**：已采纳（M9 Wave 0–2 实现；真机 PowerPoint 打开待最终复核）
- **决策**：
  1. 通过 `scripts/fetch_fonts.sh` 与 `fonts.lock.json` 获取可安装嵌入（OFL-1.1、`fsType=0`）的静态 TrueType 字体（Inter、Source Serif 4、Noto Sans SC、Noto Serif SC）至 `.fonts/`（不入库）；无头截图阶段由 `snapshot.py` 注入带引号字体名的 `@font-face` 渲染。
  2. 在 `engine.py export` 之后，由 `fonts.py` 对 `.pptx` 执行后处理：将 `ppt/theme/theme1.xml` 及 slide XML 中的 `<a:ea>` / `<a:latin>` 回写为 `style.json` 声明的目标字体（抵消只读引擎 `FONT_FALLBACK_WIN` 对 Noto Sans/Serif SC 静默映射为微软雅黑/宋体的行为），并用 `fontTools` 按全 deck 字符集子集化后封装为 W3C EOT 2.2 `.fntdata` 写入 `p:embeddedFontLst`。
  3. 同时支持随包字体输出（`--bundle-fonts`）以兼容不支持 PPTX 内嵌字体的 Apple Keynote，以及作为真机 PowerPoint 若不生效时的零返工回退方案。
  4. 霞鹜文楷轻便版与得意黑（M14）不在引擎的中文字体名单里，汉字会被改成宋体或雅黑。做法是在字体栈里紧跟引擎认识的替身（`KaiTi` / `SimHei`），导出后回写真名；用到这两种字体的 deck，主题字体按页面实际所用回写，其余 deck 沿用 `style.json`。得意黑 `fsType=8`（可编辑嵌入），OFL 1.1 允许嵌入文档。
- **排除方案**：在 `.pptx` 中裸塞 `.ttf` 或 Word `.odttf`；修改 `vendor/ppt-master` 字体映射表；强迫用户全量手装字体且不做嵌入式封装。
- **理由**：实测 CJK 子集化 EOT 仅增约 135–173 KB，既可保持只读引擎零改动，又能兼顾自动加载与 Keynote/二次编辑兜底。

## ADR-007：4 套旗舰风格 DNA、反模板 Lint 与 8 维视觉评审闭环

- **状态**：已采纳（M9 Wave 1–3 实现；A6 用户 G4 终审待拍板）
- **决策**：
  1. 将旧 8 套仅靠换色板的预设标记为 `tier: legacy`，G2 默认收敛为 4 套带完整“风格 DNA”的旗舰预设：`keynote-apple`、`editorial-magazine`、`swiss-data`、`cn-launch-stage`（各自包含网格、字号阶梯、构图母题、禁用手法、图像/图表与动效约束，以及 8 张入库 `references/exemplars/` few-shot 范例页）。
  2. 在 `deck_lint.py` 新增反模板量化规则（如 `MIN_FONT_SIZE`、`TEXT_BLOCK_COUNT`、`CARD_COUNT`、`NESTED_CARD`、`PILL_TAG_COUNT`、`KICKER_REPETITION`、`WHITESPACE_RATIO`、`ARCHETYPE_DIVERSITY`、`FONT_ROLE_MISMATCH`、`CONTENT_VERTICAL_BALANCE`）。
  3. 在 G4 流程接入 `visual_review.py` 8 维视觉评审（焦点/层级、留白、网格对齐、字体经营、色彩克制、图像质量与融合、风格一致性、远看可读性），不达标则按 `owning_layer` 回到上层修复，而非在结果上临时补丁。
- **排除方案**：继续沿用“色板换皮 + 仅查技术合规”的旧预设和纯规则检查。
- **理由**：仅靠技术合规（对比度/不越界）仍会高频产出“SaaS 卡片堆砌+小字块”的平庸模板页；风格 DNA + 范例页 few-shot + 反模板 lint + 视觉评审把设计师审美品位固化进可重复执行的工作流。

## ADR-008：用范例页校准几何阈值，并让 lint 给视觉评审封顶

- **状态**：已采纳（M11 审美收尾）
- **背景**：M9 冷启动两套 deck 在 lint 0 告警、模型自评 4.28 / 4.55 的情况下，仍有页面下半屏空 30%、中段断开 125px。原 `CONTENT_VERTICAL_BALANCE` 门槛（上 55% / 底空 35%）过松，模型评审对自己画的页打分偏高。
- **决策**：
  1. `CONTENT_VERTICAL_BALANCE` 改为两类检测：底部空洞（内容止于安全区 75% 以内且底部空 ≥27%）与中段断层（任意整条空带 ≥19% 安全区高度）。阈值取 32 张旗舰范例页实测最大值（25% / 16%）之上，并以参数化测试锁定“范例页零误报”。
  2. `visual_review.py record` 读取同一轮 `deck_lint` 结果：页面存在 `CONTENT_VERTICAL_BALANCE` 或 `WHITESPACE_RATIO` 时，`whitespace_breathing` 不得高于 3，否则拒绝写入。
  3. 返工后的 `flowos-stage`、`async-essay` 收进 `samples/` 作为旗舰质量基准，要求 lint 0 错误 0 警告；旧 3 份 legacy 样例保留为集成测试输入。
- **排除方案**：只在评审文档里提醒“别给空洞打高分”（无法约束）；按单个 deck 调阈值（会过拟合）；直接用冷启动 deck 替换旧样例（牵动全部集成测试）。

## ADR-009：先读懂内容再设计，用固定评测集验证

- **状态**：已采纳（M12 PR A–F）；用户盲选待完成
- **背景**：M11 之后页面"不难看"，但版式与内容关系弱：等权多栏、没有主角、偶有原文没有的数字。
- **决策**：
  1. 新增中间产物 `content_map.json`：把材料拆成带形状、权重、数字与必留事实的单元，大纲与分镜按单元 ID 引用。脚本出草稿，模型复核，摘录与数字逐字核对原文。
  2. 原型适配、风格推荐、文案主角、设计意图都从内容地图推导；推荐只给建议，最终由分镜与用户决定。
  3. 新规则只在新字段存在时生效，旧 deck 不受影响。
  4. 意图未达成时 `focal_hierarchy` 封顶 3 分，不新增第 9 个评审维度。
  5. 用 6 份虚构材料的评测集比较新旧流程；自评只作参考，用户盲选为准。
- **结果**：编造数字 2 → 0；首轮均分 `essay` 4.02 → 4.30，`ops-review` 4.04 → 4.07，后者未达目标。详见 `evals/report.md`。
- **排除方案**：让模型直接从原文写分镜（无法核对）；调高自评分或返工后再报首轮分（指标失去意义）。
- **遗留**：大字与图形变多后，间距类问题上升而 lint 查不出，转入 M13。

## ADR-010：竖排标题在导出后合并，而不是改画法或改引擎

- **状态**：已采纳（M14 PR N2）；PowerPoint 真机效果待验证
- **背景**：SVG 里竖排标题按字写 `<tspan>`，引擎导出后每个字是一个文本框，改一个词要动五个框。
- **决策**：`engine.py export` 在引擎导出之后、写字体之前，用 `vertical_text.py` 把同字号、同颜色、同中心、等间距的一列汉字合成一个 `vert="eaVert"` 文本框。被动画引用的单字不合并；没有竖排时文件逐字节不变。
- **排除方案**：在 SVG 里写 `writing-mode`（引擎不支持）；修改 `vendor/`（破坏完整性校验）；把标题转成图片或路径（不可编辑）。
- **代价**：macOS Quick Look 不支持竖排文本框，预览里字距偏大，以 PowerPoint 为准。

## ADR-011：叠印色算出来、画成独立图形，不用透明度

- **状态**：已采纳（M14 PR N3）；PowerPoint 真机效果待验证
- **背景**：孔版双色靠两种油墨重叠出第三种颜色。半透明图形叠放在浏览器和 PowerPoint 里得到的是普通混色，偏灰，不像油墨相乘；PowerPoint 也没有“正片叠底”。
- **决策**：`chart_kit.overprint` 按正片叠底（深色底用滤色）算出叠印色，`texture_kit.overlap` 求出两个图形的重叠部分，画成一个不透明的独立图形。深色因此可以单独改色，也可以单独做动画。
- **约束**：两种油墨含义固定，深色只用在“重叠即重点”的地方；珊瑚红对比度只有 2.55:1，只做色块，不写字。
- **排除方案**：`fill-opacity`（颜色不对）；`mix-blend-mode`（引擎不支持）；导出成图片（不可编辑）。
- **代价**：在 PowerPoint 里移动其中一个原图形，重叠部分不会跟着重算，需要重新生成该页。

## ADR-012：留白按“某一栏空了多少”检查，不按整页空多少

- **状态**：已采纳（M14 PR W）
- **背景**：冷启动的三份稿子由另一个会话匿名打分，留白都不到 4.0。直觉做法是限制空白面积，但拿 75 张打过分的页面核对，最大空白面积和留白分数几乎无关（相关系数 0.06）。
- **决策**：把页面分成左右几栏，某一栏（宽 ≥ 260px）下面空出 40% 以上才提醒。封面、章节页、大字报、引语页不查。宽度下限用来排除并排的小条目和竖排标题。
- **同时采纳**：横条图或竖柱连续超过 2 页、全套超过 3 页时提醒；`check-pages` 记下每页检查时的内容，没通过或改过的页不能进入评审。
- **局限**：阈值来自一位评委的 75 页打分，命中数很少；只有首轮分数真的上升才算有效，见冷启动复测。
- **排除方案**：限制整页空白面积（会误伤好页面）；只在说明里写“边画边查”（三份冷启动都没有照做）。

## ADR-013：重点页先写“这张图在说什么”，再动手画

- **状态**：已采纳（M14 PR U）
- **背景**：图表能回答“有多少”，但用户多次指出画面“没有表达出内涵”。只调版式和颜色解决不了。
- **决策**：封面和一两张重点页在 `design_intent.visual_idea` 写清意思、画面和对应关系，每套最多 3 页。脚本只按原文关系给方向，立意由模型写、用户选。评审时遮住文案看，画面传达不出意思时 `image_integration` 最高 3 分。
- **约束**：意思必须有原文支持；数据页仍以读得准为先。规则只对写了立意的 deck 生效。
- **排除方案**：每页都要立意（会牺牲清楚）；由脚本直接生成立意（只会套模板）；新增第 9 个评审维度（旧分数无法比较）。

## ADR-014：用全新会话和匿名打分验收 Skill

- **状态**：已采纳（M14 PR W）
- **背景**：作者自评偏高，而且作者知道开发过程，测不出“只看说明书的人能做到什么水平”。
- **决策**：在仓库外准备只含材料、需求、Skill 和工具的文件夹，由新会话从头做；第一轮画面另存一份，由另一个会话在不知来历的情况下打分。分数用来找问题，是否通过以用户盲选为准。
- **局限**：每份材料通常只做一次，不能排除运气；同样的画面两轮分数会差 0.02–0.13，更小的差距不能当真。
- **排除方案**：只看自评分；在开发会话里模拟新手（已经知道答案）。

## ADR-015：范例页要让一个东西占住画面，并且先过导出检查

- **状态**：已采纳（M20）
- **背景**：最早四套（发布会、杂志、瑞士、国内发布会）的范例页字小、图小，和后来的画风放在一起明显偏弱。
- **决策**：重做 20 页、补 8 页（总数 256 → 264）。数字、数据图形或实物放到占住画面；数据图形的长度、面积、数量按数值画。各画风文档增加“大画面做法”一节；小字最小 18px。
- **约束**：范例页除 `deck_lint` 外还要过引擎的 `quality-check --stage final`。引擎按 0.852 / 0.352 倍字号估文字上下边界，中文宋体宽度约按 1.1 倍估；超过画布的装饰大字改画成曲线。
- **局限**：重做的页没有重新匿名打分，README 里的旧分数已删掉；没有用真正的 PowerPoint 打开核对。

## ADR-016：导出后的样子以 PowerPoint 为准

- **状态**：已采纳（M32 之后）
- **背景**：第一次用真正的 PowerPoint 打开成品，发现两处浏览器预览看不出的差别。一是页面把标题放在主题的“正文”字体上，而写回字体时按 `style.json` 改成了黑体，宋体标题全部变样。二是 PowerPoint 只按奇偶规则填色，同一条路径里相叠的图形会被挖空；672 张范例页里有 393 页受影响。
- **决策**：主题字体跟着页面走，页面没写明时才用 `style.json`。导出前用 `solid_paths.py` 在临时副本里把相叠的图形合成一块，页面文件不改；明确写了 `fill-rule="evenodd"` 的洞照留。
- **约束**：合并用的 `pathops` 偶尔会算错（七巧板数据页会多出一整块颜色），所以每次合并都另用扫描线核对，对不上就换办法，都不行则保留原样并告警。没通过正式质检的页面仍由引擎拦下。
- **局限**：内嵌的英文字体在 PowerPoint 里时好时坏，数字有时会换成 Calibri 或 Arial；换过几种内嵌写法都没有改善。见 ADR-017。
- **排除方案**：改 393 张范例页（以后画的页还会犯）；把每块图形拆成单独的路径（对象太多，不好编辑）。

## ADR-017：宋体画风的数字和英文，导出时改由思源宋体画

- **状态**：已采纳（用户选定）
- **背景**：PowerPoint 整页导出图片时从不载入内嵌字体，放映时偶尔有一页没载入，Source Serif 4 的数字就变成黑体。PowerPoint 自己嵌入的同一字体也一样，换内嵌写法、加衬线提示都没用。编辑窗口和导出 PDF 正常。
- **决策**：同时用到 Source Serif 4 和 Noto Serif SC 时，`fonts.py` 在导出时把前者换成后者，较新的 Windows 多半装有它。不含汉字的一段按原宽度缩小字号，并在文字框顶上补回高度，基线不动；粗体用更粗的 Noto Serif SC Black。斜体不换。页面文件和 `style.json` 不改。
- **局限**：数字比浏览器预览略细、略高（“46”高约 5%，“10”这类窄数字高约 18%）；和汉字写在同一段里的数字不缩小、不加粗。没装思源宋体的电脑仍要靠内嵌，Inter 也一样。
- **排除方案**：数字转成图形（不能再编辑）；维持原样。
