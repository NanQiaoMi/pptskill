# 风格 DNA：`keynote-apple`（苹果发布会式）

> **设计立场**：画廊级极简舞台，**一页只讲一件事**。靠尺度反差（88–128px 巨字 vs 24px 克制正文）、45%–60% 呼吸留白与摄影级实物主视觉建立高级感，绝不用卡片、边框或药丸标签把页面做成 SaaS 仪表盘。

对应预设：`references/style-presets/keynote-apple.json`
底层映射：`engine.visual_style = "photo-editorial"` ｜ `engine.mode = "showcase"` ｜ `motion_language = "apple"`

---

## 1. 画布与网格（1280 × 720）

| 参数 | 数值 | 说明 |
|---|---:|---|
| `columns` | `12` | 12 栏对称舞台网格 |
| `margin_x` | `100px` | 左右宽留白，压缩信息区以放大呼吸感 |
| `margin_y` | `80px` | 上下大呼吸带 |
| `gutter` | `24px` | 宽栏距，避免块与块之间紧贴 |
| `baseline` | `8px` | 所有纵坐标与行步进取 8 的倍数 |
| 单栏宽 | `68px` | 精确整除：`2×100 + 12×68 + 11×24 = 1280px` |
| 安全内容区 | `x: 100..1180` (`1080px`)，`y: 80..640` (`560px`) | 允许 hero 摄影向右侧或底边单侧出血至画布边缘 |
| 留白占比目标 | `48%–62%` | 单页可见文字块不超过 4 个 |

### 12 栏起点坐标（`x`）

```text
C01=100  C02=192  C03=284  C04=376  C05=468  C06=560
C07=652  C08=744  C09=836  C10=928  C11=1020 C12=1112
中心轴线：x = 640
```

### 纵向节奏带

- **顶部静默带**：`y: 80..112`（可选极短产品/章节名，16px，绝不用全大写花哨眉题框）
- **主角区**：`y: 136..496`（单一大标题、超大 KPI 或半幅/居中实物图）
- **支撑句带**：`y: 512..584`（最多 2 行短句，不放长段说明）
- **页脚静默带**：`y: 616..648`（极低权重脚注或留空，封面页不放页脚）

---

## 2. 字体阶梯与排版角色

采用开源 OFL 几何人文无衬线组合：**Inter Display / Inter**（拉丁与数字）+ **Source Han Sans SC（思源黑体）**（中文）。字重只用 `400` / `600` / `700` 三档，靠**字号断层**而非颜色或边框区分层级。

| 角色 | 主字体（`family`） | 跨平台回退栈（`fallback`） | 字重 | 基准字号 | 允许区间 | 行高 | 字距（`tracking`） | 用途 |
|---|---|---|---:|---:|---|---:|---:|---|
| `display` | `Inter Display, Source Han Sans SC` | `Inter, Segoe UI, Microsoft YaHei, PingFang SC, sans-serif` | `700` | `88px` | `72–120px` | `1.08` | `-0.025em` | 封面主标题、金句页、章节大字 |
| `heading` | `Inter, Source Han Sans SC` | `Segoe UI, Microsoft YaHei, PingFang SC, sans-serif` | `600` | `48px` | `44–56px` | `1.18` | `-0.015em` | 内容页单句结论标题 |
| `body` | `Inter, Source Han Sans SC` | `Segoe UI, Microsoft YaHei, PingFang SC, sans-serif` | `400` | `24px` | `22–28px` | `1.55` | `0.0em` | 简短阐述（单页 ≤ 45 字） |
| `numeric` | `Inter Display, Inter` | `Segoe UI, Arial, sans-serif` | `700` | `128px` | `96–144px` | `1.00` | `-0.03em` | 超大 KPI、倍数、核心数据冲击 |
| `caption` | `Inter, Source Han Sans SC` | `Segoe UI, Microsoft YaHei, PingFang SC, sans-serif` | `500` | `16px` | `16–18px` | `1.40` | `0.01em` | 图注、口径说明、极简眉题 |

### 排版细则

1. **大字收紧**：`display` / `numeric` 必须收紧字距（`-0.025em`～`-0.03em`），消除大字号在中文与拉丁字母上的松散感。
2. **中英混排**：中文与英文/数字之间保留半角空格（例如 `快 2.4 倍`、`18 小时续航`）。
3. **行宽克制**：`body` 单行宽度不超过 7 栏（`620px`），超过就换行或删字，不做整页横贯的长段落。
4. **字号档位**：单页最多出现 3 档字号（例如 `88px + 26px + 16px`），避免 18/20/22/26px 混杂。
5. **纯文字页垂直平衡与短正文体量（`three-pillar` / `timeline`）**：当非 `statement` 页面无配图且正文合计 ≤ 40 个汉字时，正文提升至 **`≥ 24px`**（24–28px）；将主体三栏或时间轴垂直居中/锚定在安全区（`y: 80..640`），避免全部文字挤在顶部 55% 以内导致下半屏空洞；必要时可按风格 DNA 加入大号序号（`48–72px`）或 1 张画廊级产品静物图平衡版面。

---

## 3. 色彩角色与使用配比

以浅银灰画廊舞台（`#F5F5F7`）为默认底色，极黑墨水文字与单一精确蓝构成冷静克制的高级感。

| 角色 | Hex | 相对 `bg` 对比度 | 画面占比 | 使用规则 |
|---|---|---:|---:|---|
| `bg` | `#F5F5F7` | — | `68%–78%` | 画布主舞台底色，提供温润柔和的阳极氧化铝质感，而非刺眼纯白 |
| `text` | `#1D1D1F` | `15.46:1` | `12%–18%` | 主标题、核心数字、关键正文，绝不用纯 `#000000` |
| `muted` | `#5C5C61` | `6.11:1` | `5%–8%` | 副标题、图注、坐标标签、次要说明 |
| `accent` | `#0066CC` | `5.04:1` | `1%–3%` | **唯一强调色**：仅用于核心数字关键词、当前焦点柱/点、行动链接或单条强调细线 |
| `surface` | `#FFFFFF` | `16.83:1`（`text`） | `0%–8%` | 仅用于图片纯白承托底或无边框表格高亮行；**不得用来画一堆文字卡片** |
| `border` | `#D2D2D7` | — | `< 1%` | 极细 `1px` 分隔线（仅在三列对照或数据基线必须区分区域时使用） |

> **深色反转豁免**：整套 deck 允许在封面或高潮产品揭幕页局部反转至深黑舞台（`#0B0B0D` 底 + `#F5F5F7` 字），内容页全套最多 2 页、不相邻（封面和结尾另计），放在揭幕或转折处，且不得在同一页里一半白一半黑拼贴卡片。

---

## 4. 标志性构图母题（5 条，含 1280×720 坐标草图）

### 母题 1：居中巨字声明（Monumental Center Statement）
标题与副标题在垂直黄金区居中，四周 55%+ 留白，无任何装饰框线。
```text
+------------------------------------------------------------------+
|                        [100..1180, y=80]                         |
|                                                                  |
|               (x=192, y=248, w=896, h=176, center)               |
|                     把复杂，留给底层。                             |
|                        88px Bold                                 |
|                                                                  |
|               (x=284, y=456, w=712, h=56, center)                |
|             让每一次创作，都回到直觉本身。 24px muted              |
|                                                                  |
+------------------------------------------------------------------+
```

### 母题 2：左文右实物大留白（Asymmetric Product Stage）
左 5 栏纯文字（无卡片底），右 7 栏摄影级实物渲染直接融入 `#F5F5F7` 舞台，零边框。
```text
+------------------------------------------------------------------+
|  kicker (100,120,360,24)                                         |
|  display (100,168,460,220)      |   HERO PRODUCT MEDIA           |
|  主标题两行                      |   (x=620, y=72, w=580, h=576)  |
|                                 |   无边框、自然浅景深/羽化融入     |
|  body (100,424,420,96)          |                                |
|  两行克制阐述                    |                                |
|  accent link (100,548,260,28)   |                                |
+------------------------------------------------------------------+
```

### 母题 3：巨型数字 + 极简比例标尺（Hero Metric + Hairline Scale）
单个 128px 巨字占据左半画布，右侧不用复杂图表，只用 2–3 条高留白对比横条（直接标注数字，无外框）。
```text
+------------------------------------------------------------------+
|  heading (100,88,1080,64)  一句话性能结论                          |
|                                                                  |
|  numeric (100,208,480,152)     |  direct-bars (652,224,528,288)  |
|  3.2×                          |  新一代  ████████████  3.2×     |
|  accent #0066CC, 128px         |  上一代  ████          1.0×     |
|  body (100,392,460,88)         |  基准线  ███           0.7×     |
|  测试口径简述                    |  （无卡片框、无背景网格线）       |
+------------------------------------------------------------------+
```

### 母题 4：无卡片三列纯排版对比（Borderless Three-Column Editorial）
三列支柱直接落在画布底色上，仅用顶部的超短 `32×3px` 强调线或 `1px` 极细顶线定位，绝不画三个圆角白卡片。
```text
+------------------------------------------------------------------+
|  heading (100,88,1080,68)  三个决定性改变                          |
|                                                                  |
|  (100,248,332,280)     (474,248,332,280)     (848,248,332,280)   |
|  ── 1px hairline       ── 1px hairline       ── 1px hairline     |
|  01  (16px accent)     02  (16px accent)     03  (16px accent)   |
|  短标题 (32px bold)    短标题 (32px bold)    短标题 (32px bold)   |
|  两行说明 (22px)        两行说明 (22px)        两行说明 (22px)     |
+------------------------------------------------------------------+
```

### 母题 5：全幅摄影 + 底部静默文字带（Full-Bleed Horizon Caption）
上半部 72% 铺展极简摄影或硬件微距，左下角在平滑浅色/暗色安全区落一句 56–72px 主张，零边框、零角标贴纸。
```text
+------------------------------------------------------------------+
|  FULL-BLEED STUDIO PHOTO (0, 0, 1280, 720)                       |
|  主体聚焦于上半部与右侧 (x: 560..1200, y: 60..460)                |
|                                                                  |
|  --------------------------------------------------------------  |
|  headline (100, 464, 760, 112)   56px Bold                       |
|  support  (100, 588, 640, 44)    22px muted                      |
+------------------------------------------------------------------+
```

---

## 5. 明确禁用清单（Forbidden）

1. **禁止文字卡片容器**：不得在正文、要点、数据说明背后画带圆角/描边/阴影的卡片框（`<rect rx=...>` 承托文字块）。
2. **禁止药丸标签（Pill Tags）**：不得使用 `rx >= 12` 的胶囊徽章包裹分类词、年份或关键词。
3. **禁止进度条装饰**：不得在观点要点下方放无真实定量刻度的装饰性进度条。
4. **禁止多强调色**：除 `#0066CC` 外不得引入第二个高饱和色彩（禁止红绿灯标签、彩虹柱图）。
5. **禁止小号字堆砌**：正文不得 `< 22px`，注释不得 `< 16px`，单页可见文字块不超过 5 个。
6. **禁止厚重投影与硬边框**：图片与图表一律不加 `feDropShadow` 硬阴影或四边 `1px` 实体方框。
7. **禁止嵌套容器**：任何情况下禁止块套块、框套框。

---

## 6. 图像方向（Image Direction）

### 可直接传入 `image_pipeline.py` 的提示词段落（`kind: "photo"`）

> Minimalist industrial-design studio photography of precision hardware or architectural objects resting on a seamless matte cool-alabaster cyclorama (#F5F5F7), sculpted with soft overhead diffused skylight and a gentle directional rim highlight, shallow depth of field, razor-sharp material micro-texture in brushed aluminum, frosted glass, and anodized matte finish, ultra-clean uncluttered negative space occupying at least 45% of the frame for typography, quiet gallery mood, no props clutter, no harsh neon, no text or watermarks.

### 透明抠图方向（`kind: "cutout"`，按 `references/decoration.md`）

- 仅在需要单件精密硬件、磨砂光学棱镜或雕塑级金属物件悬浮于留白区时使用；
- 材质限定为：阳极氧化铝、光学白玻璃、哑光陶瓷；单页最多 1 件，绝不叠放在文字之上。

---

## 7. 图表样式规范

- **极简直接标注**：优先使用横向对比柱或单曲线演进图；数值直接写在柱末端（`24px–28px Bold`），**不放独立图例框**。
- **双色对比编码**：焦点数据列用 `accent`（`#0066CC`），对照基准列用中性浅灰（`#D2D2D7` 或 `#B8B8BF`），绝不超过 2 种数据色。
- **零图表杂音**：去掉背景网格线、去掉 y 轴竖线、去掉柱子外描边；仅保留一条 `1px` `#D2D2D7` 基线。
- **直角微倒角**：柱条圆角不超过 `3px`（或干脆 `0px`），高度 `18–24px`，条间距 ≥ 柱高本身，保持空气感。

---

## 8. 动效语言映射

- **绑定语言**：`references/motion/apple.json`（`motion_language = "apple"`）。
- **节奏原则**：`hero` 使用 `entrance_faded_zoom`（`0.6s`，`decelerate: 0.9`），`secondary` / `supporting` 仅用轻柔 `entrance_fade`（`0.4–0.5s`），`stagger = 0.09s`。
- **Morph 策略**：最适合「超大数字延续（`big-kpi` → `data-spotlight`）」或「同一产品大图从居中退至右侧（`cover-hero` → `split-media`）」。转场默认 `fade 0.5s`，章节切分 `fade 0.9s`，禁止任何弹跳或旋转。

---

## 9. 20 版式原型适配表（对照 `references/archetypes.md`）

| 类别 | 原型 ID | 风格适配说明 |
|---|---|---|
| **首选（Signature）** | `cover-hero`, `section-break`, `statement`, `big-kpi`, `split-media`, `full-bleed-overlay`, `closing-cta` | 原生契合“一页一事”原则，直接套用第 4 节构图母题，去掉一切装饰卡片 |
| **可用（需去卡片化改造）** | `two-column-compare`, `three-pillar`, `before-after`, `data-spotlight`, `pull-quote`, `timeline`, `summary-takeaways` | 去掉卡片底色与描边，改用留白和 `1px` 顶线分隔；`data-spotlight` 仅保留单组核心柱/线 |
| **避用（Avoid）** | `feature-grid`, `table-matrix`, `diagram-topology`, `process-flow`, `editorial-spread`, `callout-focus` | 高密度网格/多卡阵列/重边框色块会破坏画廊留白感；若内容需要多点拆解，优先拆分为连续 2–3 页 `statement` / `split-media` / `three-pillar` |
