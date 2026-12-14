# Wave 0 技术探针报告：PPTX 字体嵌入、无头截图字体与 OFL 字体源（S1–S3）

> 日期：2026-12-14 ｜ 对应计划：`docs/m9-aesthetic-plan.md`（Wave 0: S1 / S2 / S3）
> 环境：macOS (x86_64) · Python 3.11 (`.venv`) · `fontTools 4.69.1`（通过 `uv run --no-project --with fonttools` 隔离执行，未改动 `.venv` 与 `vendor/ppt-master/`）· Google Chrome（已安装）· PowerPoint / Keynote / LibreOffice（**本机均未安装**，已如实标注可验证与不可验证边界）

---

## 执行摘要与核心决策表

| 探针 | 核心结论 | 置信度 / 验证状态 | 对 Wave 1 的落地建议 |
|---|---|---|---|
| **S1 PPTX 字体嵌入** | 1) PowerPoint `p:embeddedFontLst` 要求 **W3C EOT 格式**（`.fntdata`，`application/x-fontdata`，魔数 `0x504C`）+ `<p:presentation embedTrueTypeFonts="1" saveSubsetFonts="1">`，**不能**直接放裸 `.ttf` 或 Word 的 XOR 混淆 `.odttf`。<br>2) `fontTools` 子集化中文 6 页 deck（350 字符 / 282 汉字）：Inter Reg+Bold 仅增 **15.2 KB**（zip 后），Noto Sans SC Reg+Bold 仅增 **118.7 KB**（总增量 **+134.6 KB**，耗时 **2.94 s**）。<br>3) **重大发现**：只读引擎 `vendor/ppt-master` 的 `FONT_FALLBACK_WIN` 会把 `Noto Sans SC` / `Source Han Sans SC` 静默改写成 `Microsoft YaHei`（宋体改写成 `SimSun`）——无论 EMBED 还是 BUNDLE，**导出后都必须由设计层回写 `theme1.xml` 及 slide 中的 `<a:ea>`**。<br>4) **推荐方案：EMBED（主）+ BUNDLE（兜底）**；在用户真机 PowerPoint 验过一份样本前，以 **EMBED + 随包 `fonts/` + `FONTS_README.md`** 双轨最稳妥（Keynote 完全不支持 PPTX 内嵌字体，必须靠随包安装）。 | 规范与打包链路：**高（已实测通过 `python-pptx`、全量 XML、EOT 回读、`vendor/ppt-master` `capture_embedded_fonts()`）**；PowerPoint 真机渲染：**未验证（本机无 PowerPoint/Keynote/LibreOffice）** | 1) `pyproject.toml` 新增 `fonttools` 依赖；<br>2) `fonts.py` 实现“导出后回写 `<a:ea>`/`theme1.xml` + `fontTools` 子集化 + EOT 2.2 封装写入 + 可选 `--bundle-fonts`”；<br>3) 请用户在真机 PowerPoint 打开 `product-launch-noto-ttf.pptx` 做 30 秒最终确认，若不生效立即退回纯 BUNDLE。 |
| **S2 截图字体** | 在 `snapshot.py` 既有的临时 HTML wrapper 中注入 `@font-face`（`url('file:///abs/path/.fonts/xxx.ttf') format('truetype')` + `font-display:block`），配合现有 `--allow-file-access-from-files`，**无需系统安装字体、无需本地 HTTP 服务、无需 base64 内联**，即可让无头 Chrome 完整渲染 `Source Serif 4` 与 `Noto Serif SC`（思源宋体）。<br>**重大坑点（实测踩中）**：CSS 中含数字的字体名（如 `Source Serif 4`）**必须加引号**（`'Source Serif 4'`），否则 Blink 会静默丢弃整条 `font-family` 声明（包括后面的中文字体回退），像素差异为 `0.0%`；加引号后像素差异立刻达到 **4.26%（39,254 像素）**，肉眼对比确认中英文均为清晰衬线体。 | **100% 实测验证**（已产出 before/after/对比三张 PNG 并目视核对） | `snapshot.py` 在 `_html_wrapper()` 中自动扫描 `.fonts/` 注入 `@font-face`（同时别名映射 `Source Han Sans SC` → `NotoSansSC-*.ttf`、`Source Han Serif SC` → `NotoSerifSC-*.ttf`）；`deck_lint.py` 新增规则检查含数字/空格的 `font-family` 必须加引号。 |
| **S3 字体获取** | 4 个目标字体族全部找到 **OFL-1.1**、`fsType=0`（允许可安装嵌入）的官方静态/可变 TTF 源并实测下载校验 sha256（见 `docs/spikes/fonts.lock.json`）。<br>**重大发现**：Adobe 官方静态 CJK 包只有 **CFF `.otf`**（无静态 `.ttf`），而 Google Fonts API（`fonts.gstatic.com`）直接提供 **30,796 字形全量简体中文静态 TrueType `.ttf`**（`Noto Sans SC` 2.004-H2 / `Noto Serif SC` 2.003-H1，与思源黑体/宋体同源同形）；同时 `adobe-fonts/source-han-*` 的 GitHub tag（`2.005R` / `2.003R`）提供不可变 `raw.githubusercontent.com` **Variable TTF（`glyf` 轮廓）**作为无 CDN 依赖的离线镜像备选。 | **100% 实测下载并通过 `fontTools` 校验**（30 个文件全部落盘 `.fonts/` 并记录 `sha256`、`bytes`、`fsType`、`glyphs`） | `fetch_fonts.sh` 优先从 `fonts.lock.json` 中 `role="primary"` 下载静态 `.ttf`（全部 `glyf` 轮廓，兼顾子集速度 2.9s 与 PowerPoint 兼容性），所有下载走 `raw.githubusercontent.com` 或 `fonts.gstatic.com`（实测本机网络 `github.com/releases/download` 重定向 `release-assets.githubusercontent.com` 会出现 TLS EOF，避开 zip 资产更稳）。 |

---

## S1 · PPTX 字体嵌入技术探针

### 1.1 规范与格式考据（ECMA-376 / MS-OI29500 / W3C EOT）

1. **PresentationML 元数据（ECMA-376 Part 1 §19.2.1.10 `embeddedFontLst`）**：
   - `ppt/presentation.xml` 根元素 `<p:presentation>` 必须携带 `embedTrueTypeFonts="1"`（可选 `saveSubsetFonts="1"`），否则 PowerPoint 会**静默忽略** `<p:embeddedFontLst>`。
   - `<p:embeddedFontLst>` 按 CT_Presentation schema 顺序位于 `<p:defaultTextStyle>` 之前（与 `vendor/ppt-master/scripts/svg_to_pptx/pptx_package/builder.py` 第 6767–6775 行一致）。
   - 每个 `<p:embeddedFont>` 包含 `<p:font typeface="..." panose="..." pitchFamily="..." charset="..."/>` 以及最多 4 个字重/斜体槽位：`<p:regular r:id="..."/>`、`<p:bold r:id="..."/>`、`<p:italic r:id="..."/>`、`<p:boldItalic r:id="..."/>`。
   - **RIBBI 4 槽位限制**：OOXML 单个 `<p:embeddedFont>` 只能挂载 Regular / Bold / Italic / BoldItalic 四个槽位。因此 `Medium (500)` 或 `Black/Heavy (900)` 等非 RIBBI 字重，必须按其 Windows `nameID=1` 家族名（例如 `Noto Sans SC Black`、`Inter Medium`）作为**独立 `<p:embeddedFont>` 条目**嵌入，且在 slide `<a:latin>` / `<a:ea>` 中引用对应的 `nameID=1` 名称。
2. **Content Type 与二进制载荷格式（`[MS-OI29500]` & W3C EOT Member Submission）**：
   - `[Content_Types].xml` 注册 `<Default Extension="fntdata" ContentType="application/x-fontdata"/>`，`ppt/_rels/presentation.xml.rels` 使用关系类型 `http://schemas.openxmlformats.org/officeDocument/2006/relationships/font` 指向 `fonts/fontN.fntdata`。
   - 根据 Microsoft `[MS-OI29500]`（*Office Implementation Information for ISO/IEC 29500*）：虽然 ECMA-376 原文把 `application/x-fontdata` 定义为位图字体，但 **PowerPoint 实际用 `application/x-fontdata` + `.fntdata` 存储 W3C Embedded OpenType (EOT) 封装的矢量字体**（区别于 Word `.docx` 使用的 `application/vnd.openxmlformats-officedocument.obfuscatedFont` + `.odttf` XOR 混淆格式）。
   - **关键结论**：`.fntdata` **不是裸 `.ttf`**，也**不是 Word 的 `.odttf`**，而是 **W3C EOT 头部 + 原始 TrueType 字节流**：
     - 版本 `0x00020002`（EOT 2.2，小端序）
     - 固定 80 字节头含 `EOTSize`、`FontDataSize`、`Version=0x00020002`、`Flags`（子集且不压缩不加密时置 `TTEMBED_SUBSET = 0x00000001`，不设 `TTEMBED_TTCOMPRESSED = 0x00000004` 和 `TTEMBED_XORENCRYPTDATA = 0x10000000`）、`FontPANOSE[10]`、`Charset`、`Italic`、`Weight`、`fsType=0`、`MagicNumber = 0x504C ("LP")`、`UnicodeRange1..4`、`CodePageRange1..2`、`head.CheckSumAdjustment`、4 个保留 `uint32`；
     - 后接 UTF-16LE 编码的 `FamilyName` / `StyleName` / `VersionName` / `FullName` / `RootString`（空串表示不限制域名，合法适用于 OFL 字体），每个串前带 2 字节 `Padding=0x0000` + 2 字节长度；
     - 再接 `RootStringCheckSum = sum(RootString) ^ 0x50475342`（W3C EOT §4.3.2 `CS_XORKEY`，错一个字节即会被判定篡改）、`EUDCCodePage=0`、`Padding6=0`、`SignatureSize=0`、`EUDCFlags=0`、`EUDCFontSize=0`；
     - 最后紧跟未压缩的 TrueType SFNT 字节流 `FontData[FontDataSize]`。
   - 置信度评估：规范字段均从 W3C EOT 官方文档原文（`https://www.w3.org/submissions/EOT/`）与 LibreOffice EOT 导出实现交叉印证，结构准确率高；但因本机无 PowerPoint，未能直接目测真机渲染，需由用户在真机 PowerPoint 复核一次。

### 1.2 只读引擎 `vendor/ppt-master` 行为核查（关键发现！）

1. **`vendor/ppt-master/scripts/pptx_embedded_fonts.py` 与 `builder.py`（L6697–6788）**：
   - 引擎当前把 `.fntdata` 视为**不透明二进制载荷**，用于保留“导入 PPTX → SVG → 导出 PPTX”往返时的原内嵌字体；校验规则要求：根元素必须是 `p:embeddedFontLst`，槽位仅限 `{regular, bold, italic, boldItalic}` 且仅含 `r:id`，目标路径必须是 `ppt/fonts/*.fntdata`，Content Type 为 `application/x-fontdata`。
   - 我们的原型输出直接通过了 `pptx_embedded_fonts.capture_embedded_fonts()` 严格校验。
2. **隐藏陷阱：`FONT_FALLBACK_WIN` 静默替换中文字体（`vendor/ppt-master/scripts/svg_to_pptx/drawingml/utils.py` L97–150）**：
   - 经代码审读与实测验证，只读引擎内置了 Windows 安全字体映射表：
     - `'Noto Sans SC'` / `'Noto Sans CJK SC'` / `'Source Han Sans SC'` → 强制映射为 **`'Microsoft YaHei'`**
     - `'Noto Serif SC'` / `'Noto Serif CJK SC'` / `'Source Han Serif SC'` → 强制映射为 **`'SimSun'`**
     - `'Inter'` / `'Source Serif 4'` 不在映射表中，会原样保留在 `<a:latin>`（`svg_quality_checker.py` 仅报非阻塞 warning：`Font stack exports non-PPT-safe typeface(s) to PPTX (latin=Inter)`）。
   - **实测证据**：将 `samples/product-launch` 的 6 张 SVG 改为 `font-family="'Inter', 'Noto Sans SC'"` 后跑 `engine.py quality-check` + `engine.py export`：
     ```text
     quality-check rc: 0  (6 warnings, 0 errors)
     export rc: 0
     Slide XML typefaces emitted by ppt-master: [('cs', '+mn-cs'), ('ea', '+mn-ea'), ('latin', '+mn-lt')]
     Theme XML typefaces emitted by ppt-master: [('latin', 'Inter'), ('ea', 'Microsoft YaHei'), ('cs', 'Inter'), ...]
     ```
   - **架构含义**：因禁止修改 `vendor/ppt-master/`，设计层（`skill/deck-designer/scripts/fonts.py`）**必须在 `engine.py export` 之后对 `.pptx` 做后处理**，把 `ppt/theme/theme1.xml`（以及 slide XML 中任何显式 `<a:ea typeface="Microsoft YaHei"/>` / `"SimSun"`）回写为 `style.json` 声明的目标中文字体（如 `Noto Sans SC` / `Noto Serif SC`），否则即使嵌入或本地安装了字体，PowerPoint 依然只会去渲染微软雅黑 / 宋体！
   - 此外，`vendor/ppt-master` 导出的形状包裹在 `<p:grpSp>` 分组内，`python-pptx` 顶层 `slide.shapes` 遍历 `shape.has_text_frame` 会返回 0 字符；提取全 deck 字符必须直接遍历 `ppt/slides/slide*.xml`（及 notes）中的 `<a:t>` 节点。

### 1.3 原型脚本与实测子集体积（`docs/spikes/embed_fonts_proto.py`）

基准测试输入：用 `engine.py export` 现场导出的 `work/spike/product-launch/exports/product-launch.pptx`（6 页中英双语发布会 deck，原始大小 **587,874 B**，去重字符 **350** 个，其中汉字 **282** 个、ASCII **59** 个）。

执行命令：
```bash
.venv/bin/python skill/deck-designer/scripts/engine.py quality-check work/spike/product-launch
.venv/bin/python skill/deck-designer/scripts/engine.py export work/spike/product-launch -o work/spike/product-launch/exports/product-launch.pptx

for mode in noto-ttf source-han-vf source-han-otf; do
  uv run --no-project --with fonttools --with python-pptx --with lxml \
    python docs/spikes/embed_fonts_proto.py \
    work/spike/product-launch/exports/product-launch.pptx \
    work/spike/product-launch/exports/product-launch-$mode.pptx \
    --fonts-dir .fonts --cjk-mode "$mode"
done
```

实测结果对比表（均含 `Inter` Regular+Bold + 1 套 CJK Regular+Bold，共 4 个 `.fntdata`）：

| 方案 / 字体组合 | 原始单文件体积 | 轮廓格式 | 子集后 SFNT | EOT 2.2 载荷 | PPTX ZIP 内体积 | 字形数变化 | 总 PPTX 增量 | 耗时 |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| **Inter Regular** | 324.8 KB | TTF (`glyf`) | 13.0 KB | 13.2 KB | 7.5 KB | 2,871 → 91 | — | — |
| **Inter Bold** | 326.5 KB | TTF (`glyf`) | 13.0 KB | 13.2 KB | 7.7 KB | 2,871 → 91 | — | — |
| **Noto Sans SC Reg + Bold（静态 TTF，推荐）** | 10.54 MB × 2 | **TTF (`glyf`)** | 85.7 + 85.6 KB | 86.0 + 85.9 KB | 59.1 + 59.7 KB | 30,796 → 371 | **+134.6 KB (+22.9%)** | **2.94 s** |
| **Source Han Sans CN VF（实例化静态 TTF）** | 17.75 MB (VF) | **TTF (`glyf`)** | 87.6 + 87.5 KB | 87.8 + 87.8 KB | 59.7 + 60.4 KB | 31,072 → 371 | **+135.9 KB (+23.1%)** | 33.16 s* |
| **Source Han Sans CN OTF（静态 CFF）** | 8.43 + 8.57 MB | OTF (`CFF`) | 76.5 + 78.0 KB | 76.8 + 78.3 KB | 66.4 + 67.5 KB | 31,072 → 368 | +149.7 KB (+25.5%) | 2.46 s |
| **Source Serif 4 + Noto Serif SC（静态 TTF）** | 262 KB / 14.79 MB | **TTF (`glyf`)** | 18.1+18.2 / 115.2+115.2 KB | 18.4+18.5 / 115.5+115.5 KB | 9.3+10.0 / 76.1+77.2 KB | 30,819 → 371 | **+173.2 KB (+29.5%)** | ~3.2 s |

> \*注：`source-han-vf` 耗时 33.16 s 是因为原型先对 31,072 字形的 VF 全量 `instantiateVariableFont` 再子集化；如果改为先对 VF 子集化（保留 371 字形）再 `instantiateVariableFont`，预计耗时可降至 ~2 s。但静态 `NotoSansSC-*.ttf` 无需实例化且自带标准 `nameID 1/2` 表，更简单可靠。
> 另注：CFF `.otf` 虽然未压缩体积极小（76.5 KB vs 85.7 KB），但进入 PPTX ZIP 后反而**比 `glyf` TTF 更大**（66.4 KB vs 59.1 KB），且在 PowerPoint 跨平台嵌入中兼容性远差于 TrueType `glyf`（详见 S3）。

### 1.4 校验结果与诚实边界声明

- **已验证通过**：
  1. `python-pptx` `Presentation(out_path)` 全部成功重开（6 slides，零异常）；
  2. ZIP 内所有 `.xml` / `.rels` 全部通过 `ElementTree` 严格解析；
  3. 每个写入的 `ppt/fonts/fontN.fntdata` 通过 `verify_eot_payload()` 解析 EOT 头（校验 `EOTSize`、`MagicNumber == 0x504C`、`Version == 0x00020002`）并把内层 `FontData` 重新加载进 `fontTools.ttLib.TTFont`；
  4. 通过 `vendor/ppt-master/scripts/pptx_embedded_fonts.py` 的 `capture_embedded_fonts()` 契约校验（`vendor_contract_ok: true`，识别出 `["Inter", "Noto Sans SC"]` / `["Source Serif 4", "Noto Serif SC"]`）。
- **本机无法验证（必须诚实声明）**：
  - 已通过 `ls /Applications` 与 Spotlight `mdfind` 检查确认，本机**未安装 Microsoft PowerPoint、Apple Keynote 或 LibreOffice**。
  - 因此**未能在真机 PowerPoint / Keynote 中实际打开并目视确认字体未被替换**。

### 1.5 S1 决策建议：EMBED vs BUNDLE

**推荐方案：默认 `EMBED`（EOT 2.2 子集静态 TTF）作为主机制 + `BUNDLE`（随包 `fonts/` 与安装说明）作为并行兜底/回退。**

| 维度 | EMBED（子集化 EOT 2.2 内嵌） | BUNDLE（随包静态字体 + 安装说明） |
|---|---|---|
| 接收方打开成本 | **零操作**（PowerPoint Windows / Mac M365 自动加载） | 需用户双击安装字体并重启 PowerPoint/Keynote |
| 体积开销 | 极低（6 页双语 deck 仅 **+135–173 KB**；15 页估算 +300–500 KB） | 完整可编辑字体约 20–40 MB（2 个 CJK 字重）；子集化则用户无法输入新汉字 |
| Apple Keynote 支持 | **不支持**（Keynote 导入 PPTX 时完全忽略 `p:embeddedFontLst`） | **完全支持**（安装进 Font Book 后即生效） |
| 接收方二次编辑中文 | 仅限 deck 已有字集，新打字会回退系统字体 | **完整字库可自由编辑** |
| 非 RIBBI 字重（Medium/Black） | 需按 `nameID=1` 拆独立 `embeddedFont` 且需真机验证 | 安装完整字族后直接可用 |

**落地策略建议（供 Claude / 用户拍板）**：
1. Wave 1 在 `skill/deck-designer/scripts/fonts.py` 实现 **post-export `<a:ea>`/`theme1.xml` 回写 + EOT 2.2 子集嵌入**（成本极低，~150 行纯 Python + `fontTools`）；
2. **验收门槛**：在 Wave 1 合并前，由用户在装有 PowerPoint 的电脑上实际打开一份 `work/spike/product-launch/exports/product-launch-noto-ttf.pptx` 做 30 秒验证；
3. **回退与 Keynote 保障**：无论 PowerPoint 验证结果如何，同时支持 `--bundle-fonts`（在 `exports/fonts/` 下输出本 deck 用到的完整静态 `.ttf` 与一页 `FONTS_README.md` 提示 macOS Keynote / 深度编辑用户双击安装）；若真机 PowerPoint 测试发现任何字体替换问题，直接将默认模式切为 `BUNDLE` 即可，零返工。

---

## S2 · 无头 Chrome 截图字体探针

### 2.1 技术方案

检查 `skill/deck-designer/scripts/snapshot.py` 发现：它本身已将 SVG 内联写入与 SVG 同目录的临时 `.snapshot-*.html` 包装页，并传入 `--allow-file-access-from-files` 启动无头 Chrome。

原型 `docs/spikes/snapshot_fonts_proto.py` 验证了零侵入方案：
- 直接在 HTML wrapper 的 `<style>` 顶部注入指向 `<repo>/.fonts/*.ttf` 绝对 `file://` URI 的 `@font-face` 规则（设 `font-display: block`），并将 `--virtual-time-budget` 设为 `2000`（保证 10–15 MB CJK 字体从本地磁盘解码完毕再截图）。
- 无需安装系统字体、无需起本地 HTTP 服务、无需转 base64 data URI（15 MB CJK 字体转 base64 会拖慢单页渲染）。

### 2.2 实测踩坑与关键发现（CSS 字体名引号规则）

首次运行时，SVG 根属性写作未加引号的 `font-family="Source Serif 4 Display, Source Serif 4, Noto Serif SC"`，实测结果竟为：
- `file-uri`: `changed_pixels = 0`
- `file-uri + --disable-web-security`: `changed_pixels = 0`
- `localhost HTTP server`: `changed_pixels = 0`
- `data-uri`: `changed_pixels = 0`

**根因定位**：根据 CSS Fonts Level 3/4 语法，未加引号的字体名由 `<custom-ident>` 序列构成，而**独立数字 `4` 会被词法分析器解析为 `<number>` 而非 `<ident>`**，导致 Chromium/Blink **判定整条 `font-family` 声明非法并静默丢弃**（连带其后的 `Noto Serif SC` 也被抛弃！）。

将 SVG 属性改为带单引号的 `font-family="'Source Serif 4 Display', 'Source Serif 4', 'Noto Serif SC'"` 后，立刻在最简 `file-uri` 模式下一次成功！

### 2.3 实测命令与前后对比证据

```bash
.venv/bin/python docs/spikes/snapshot_fonts_proto.py --mode file-uri
```

输出摘要：
```json
{
  "chrome": "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "mode": "file-uri",
  "font_face_rules": 24,
  "before": { "size": [1280, 720], "bytes": 208439, "returncode": 0 },
  "after":  { "size": [1280, 720], "bytes": 214393, "returncode": 0 },
  "diff": {
    "mean_luma_diff": 4.694,
    "changed_pixels": 39254,
    "changed_ratio": 0.0426
  }
}
```

生成图像文件（已目视核对）：
- 渲染前（无 `@font-face`，回退系统 PingFang SC / Helvetica）：`docs/spikes/img/s2_before_os_fallback.png`
- 渲染后（`@font-face` 加载 `.fonts/` 下的 `Source Serif 4` + `Noto Serif SC`）：`docs/spikes/img/s2_after_local_fonts.png`
- 上下对比图：`docs/spikes/img/s2_before_after_compare.png`

目视确认结果：
- 大标题「把创造流，接回来。」与副标题「让想法、素材与决策共享同一条流。」从无衬线苹方体完整变为**思源宋体（Noto Serif SC Bold / Regular）**（清晰可见横细竖粗与宋体三角顿笔）；
- 英文与数字（`FLOWOS 2027 / PRODUCT LAUNCH`、`+8.2h`、`-74%`、`FLOWOS KEYNOTE DECK`）完整变为 **Source Serif 4** 衬线体。
- **附带排版观察**：`Source Serif 4 Display` 是面向 36–120px 大标题的高对比光学切面，若在 11–12px 小号 UI 文字上继承使用会显得笔画过细；Wave 1 `typography.md` 应明确 `Display` 光学版本仅用于 `display` / `heading`（≥36px），正文与注释一律用 `Source Serif 4` 正文版。

---

## S3 · OFL 开源字体官方源、版本与格式分析

完整 30 个已下载文件的 `family` / `weight` / `url` / `version` / `license` / `sha256` / `bytes` 见 [`docs/spikes/fonts.lock.json`](fonts.lock.json)。

### 3.1 四大字体族推荐源汇总（全部已实测下载并校验 `OFL-1.1`、`fsType=0`）

| 字体族 | 推荐源与版本 | 格式与轮廓 | 核心字重文件（单文件体积） | 说明 |
|---|---|---|---|---|
| **Inter** | 主源：Google Fonts v21 静态 TTF（上游 `rsms/inter v4.1` / `4.001`）<br>备选/Display 光学轴：`google/fonts@e1d6480` VF TTF | 静态 TTF (`glyf`) + VF TTF (`opsz` 14..32, `wght` 100..900) | `Inter-Regular.ttf` (325 KB)<br>`Inter-Medium.ttf` (325 KB)<br>`Inter-Bold.ttf` (326 KB)<br>`Inter-Black.ttf` (327 KB)<br>`Inter[opsz,wght].ttf` (877 KB) | 静态 TTF 开箱即用；`keynote-apple` 如需真正的 Inter Display，可从 `Inter[opsz,wght].ttf` 用 `fontTools` 按 `opsz=32` 实例化，或从 `rsms/inter` tag `v4.1` 的 `docs/font-files/InterDisplay-*.woff2` 转 TTF。 |
| **Source Serif 4** | 主源：`adobe-fonts/source-serif` GitHub tag `4.005R` 直链 `raw.githubusercontent.com/.../TTF/` | 静态 TTF (`glyf`) | `SourceSerif4-Regular.ttf` (262 KB)<br>`SourceSerif4-Semibold.ttf` (272 KB)<br>`SourceSerif4-Bold.ttf` (272 KB)<br>`SourceSerif4-It.ttf` (188 KB)<br>`SourceSerif4Display-Regular.ttf` (297 KB)<br>`SourceSerif4Display-Bold.ttf` (302 KB) | 官方不可变 GitHub tag 直链，无需解压 zip；注意 Source Serif 4 无 Medium (500)，提供 Semibold (600) 与 Bold (700)。 |
| **Noto Sans SC（思源黑体 SC）** | 主源：Google Fonts v41 静态 TTF（`2.004-H2`，30,796 字形全量简中）<br>GitHub 不可变备选：`adobe-fonts/source-han-sans@2.005R` `SourceHanSansCN-VF.ttf` (17.75 MB) | **静态 TTF (`glyf`)** | `NotoSansSC-Regular.ttf` (10.54 MB)<br>`NotoSansSC-Medium.ttf` (10.53 MB)<br>`NotoSansSC-Bold.ttf` (10.53 MB)<br>`NotoSansSC-Black.ttf` (10.52 MB) | 与思源黑体完全同源同设计；Google Fonts 静态 TTF 直接给出 **`glyf` 二次贝塞尔轮廓**，完美绕开 Adobe 官方静态包只有 CFF `.otf` 的限制。 |
| **Noto Serif SC（思源宋体 SC）** | 主源：Google Fonts v36 静态 TTF（`2.003-H1`，30,819 字形全量简中）<br>GitHub 不可变备选：`adobe-fonts/source-han-serif@2.003R` `SourceHanSerifCN-VF.ttf` (25.13 MB) | **静态 TTF (`glyf`)** | `NotoSerifSC-Regular.ttf` (14.79 MB)<br>`NotoSerifSC-Medium.ttf` (14.79 MB)<br>`NotoSerifSC-Bold.ttf` (14.78 MB)<br>`NotoSerifSC-Black.ttf` (14.79 MB) | 同上，完整简中静态 TrueType 轮廓，实测 `fontTools` 子集化与 Chrome 渲染全部正常。 |

### 3.2 CJK OTF (CFF) vs TTF (`glyf`) 对 PPTX 嵌入的影响

1. **格式差异**：Adobe 官方 `SubsetOTF/CN/SourceHanSansCN-*.otf` 与 `notofonts/noto-cjk` `SubsetOTF/SC/NotoSansSC-*.otf` 均为 **OpenType-PS（CFF 三次贝塞尔轮廓）**，Adobe/Google 的 GitHub Release **均不提供静态 `.ttf`**，只提供 Variable TTF（`SourceHanSansCN-VF.ttf` / `NotoSansSC-VF.ttf`）和静态 CFF OTF；而 Google Fonts CDN（`fonts.gstatic.com`）则基于上游 VF 预编译了全量简体中文**静态 TrueType `.ttf`（`glyf` 二次贝塞尔轮廓）**。
2. **对 PowerPoint 嵌入的影响**：
   - Microsoft 官方文档明确指出 PowerPoint 嵌入字体最稳定的是 **TrueType 轮廓（`.ttf`）**；CFF `.otf` 在 Windows/macOS PowerPoint 跨平台保存或打开时经常出现 *"Some of your fonts cannot be saved with the presentation"* 或静默回退；W3C EOT 规范亦注明 MicroType Express 压缩不得用于 CFF 轮廓。
   - **实测体积反而更优**：在 `product-launch.pptx` 上，静态 `NotoSansSC-*.ttf` 子集并打包进 PPTX ZIP 后为 **59.1 / 59.7 KB**，比 `SourceHanSansCN-*.otf`（CFF）的 **66.4 / 67.5 KB** 更小！
   - **因此 Wave 1 强烈推荐统一采用静态 TrueType `.ttf`**（`Noto Sans SC` / `Noto Serif SC` + `Inter` + `Source Serif 4`），仅把 Adobe GitHub `SourceHan*CN-VF.ttf` 作为 CDN 不可达时的离线兜底源（可通过 `fontTools` 先子集化再实例化）。

---

## 开放风险与 Wave 1 行动清单

1. **【P0 · 待真机验证】PowerPoint 实际打开验证**：本机无 PowerPoint / Keynote / LibreOffice。建议 Claude 或用户在装有 PowerPoint（macOS / Windows）的机器上打开本次产出的 `work/spike/product-launch/exports/product-launch-noto-ttf.pptx`（或重跑 `embed_fonts_proto.py` 生成），验证 `Inter` 与 `Noto Sans SC` 是否在不安装本机字体的前提下正确生效。
2. **【P0 · 必做】后处理回写 `vendor/ppt-master` 字体映射**：因 `vendor/ppt-master` 只读且 `FONT_FALLBACK_WIN` 强制把 `Noto Sans SC` → `Microsoft YaHei`、`Noto Serif SC` → `SimSun`，Wave 1 的 `fonts.py` 必须在导出后同时回写 `ppt/theme/theme1.xml` 和 `ppt/slides/slide*.xml` 中所有被替换的 `<a:ea>` 节点。
3. **【P1】非 RIBBI 字重（Medium / Black / Heavy）在 PPTX 中的映射**：`cn-launch-stage` 与 `keynote-apple` 需要 Heavy/Black (900) 标题。OOXML `p:embeddedFont` 每个家族仅支持 regular/bold/italic/boldItalic 4 槽，Wave 1 需按 `Noto Sans SC Black` / `Inter Black` 独立 `typeface` 挂载（并在 SVG 层面确保对应粗体标题显式引用或由 `fonts.py` 按 `font-weight="900"` 映射）。
4. **【P1】Google Fonts `fonts.gstatic.com` URL 稳定性**：`fonts.gstatic.com/s/notosanssc/v41/...` 带版本号 `v41` 通常长期有效，但不如 GitHub release tag 永久保证。`fetch_fonts.sh` 应做 sha256 校验，并在主 URL 404 时给出清晰提示或回退到 `raw.githubusercontent.com/adobe-fonts/source-han-*` 的 VF TTF。
5. **【P1】网络可靠性观察**：本机测试 `github.com/.../releases/download/...`（重定向到 `release-assets.githubusercontent.com`）多次出现 TLS `SSL_ERROR_SYSCALL` / `SSLEOFError`，而 `raw.githubusercontent.com` 与 `fonts.gstatic.com` 100% 稳定高速。`fonts.lock.json` 主源避开 GitHub Release zip 重定向，显著提升了国内与代理环境下的安装成功率。
6. **【P2】CSS `font-family` 引号规范**：凡含数字或空格的字体名（尤其是 `'Source Serif 4'`、`'Source Serif 4 Display'`）在 SVG `font-family` 中必须用单引号包裹；Wave 1 应在 `snapshot.py` 中做自动容错引号归一化，并在 `deck_lint.py` 中报错提醒。
7. **【P2】`.venv` 新增依赖**：当前 `.venv` 未安装 `fontTools`，Wave 1 需在 `pyproject.toml` 和安装文档中声明 `fonttools`（无需 `brotli`，因直接下载 `.ttf`）。
