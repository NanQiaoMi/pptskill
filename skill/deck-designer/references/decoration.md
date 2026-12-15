# 装饰细节与视觉质感指南（PPT-Safe）

好的装饰**不抢戏、不堆砌**，只做两件事：**建立空间层次**（光影、景深、框线）与**增强语义锚点**（双色图标、角落基准标、流程节点）。以下全部手法均兼容 `ppt-master` SVG 质检与原生 `.pptx` 导出。

---

## 1. 环境光晕与卡片质感（`<defs>`）

严禁使用 CSS `<style>` 或 `class`；所有渐变与柔影全部写在根 `<svg>` 的 `<defs>` 内并用 `url(#id)` 引用。

### 1.1 柔和环境光晕（`<radialGradient>`）

- **浅色纸张/编辑风**：在视觉焦点（如右上角、主数字背后）铺一层极淡的暖色径向光晕（`stop-opacity="0.10" → "0"`），打破纯白/纯米白大面积死板感。
- **深色科技风**：在主图形或核心 KPI 后方铺冷青/主强调色径向微光（`stop-opacity="0.22" → "0"`），营造景深而非霓虹刺眼感。

### 1.2 卡片微渐变与统一光源柔影

```xml
<linearGradient id="cardSurface" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0%" stop-color="#192235" />
  <stop offset="100%" stop-color="#121826" />
</linearGradient>
<filter id="cardSoft" x="-12%" y="-12%" width="124%" height="130%">
  <feDropShadow dx="0" dy="8" stdDeviation="12" flood-color="#0B0F17" flood-opacity="0.10" />
</filter>
```

- 同一套 deck 的投影方向与模糊半径保持一致（如 `dx="0" dy="8"`），避免多光源打架。
- 卡片顶部可加 `28–40px` 宽、 `3–4px` 高的强调色短横条（`rx="2"`），取代生硬的整圈高饱和边框。

---

## 2. 建筑感网格与克制框线

把细线、页码、底纹数字等辅助元素放进 `<g id="folio" data-pptx-role="decoration" data-pptx-bounds="...">`：

1. **网格细线（Hairlines）**：`1px` 极低对比边框色（`stroke-opacity="0.45–0.75"`）划定左右分栏或页眉/页脚安全带。
2. **角落取景框（`L`-Brackets）**：在封面、跨页主图或核心数据区四角放 `14–18px` 细折线角标（`stroke-width="1.5"`），建立杂志排版或工程仪表盘的精致收边。
3. **低透明度底纹序号（Watermark Numerals）**：在大数字或章节点位放 `opacity="0.06–0.10"` 的超大衬线/无衬线编号（如 `01` / `02`），必须放在 `data-pptx-role="decoration"` 组内以免触发内容字号档位计数。
4. **流程连接线与节点**：三栏流程或时间线卡片之间，用 `1.5px` 连接线 + 实心/外环小圆点串联阅读动线，让“先后顺序”一眼可见。

---

## 3. Phosphor Duotone 双色矢量图标

`vendor/ppt-master/templates/icons/phosphor-duotone/` 内置完整双色（`256×256` 坐标系）矢量图标库，**严禁手搓 2–3 条线充当图标**。

### 推荐工作流

1. **同步嵌入（推荐）**：
   - 执行 `engine.py sync-icons "$DECK" phosphor-duotone/<name> ...`；
   - SVG 内放置 `<use data-icon="phosphor-duotone/<name>" x="..." y="..." width="24" height="24" fill="#..."/>`；
   - 运行 `engine.py finalize "$DECK" --only embed-icons align-images` 自动展开为内联双色 `<g>`。
2. **标准放置容器**：在图标外放一个 `38–44px` 方形浅底徽章（`rx="10"` 或直角微底色），图标居中缩放为 `20–24px`（`scale(0.0859375)` 对应 `22px`），既稳重又不会孤零零悬浮。

### 按风格常用图标建议

| 风格/主题 | 推荐 `phosphor-duotone/*` 图标 |
|---|---|
| 效率 / 异步写作 / 编辑 | `clock-countdown`, `pencil-line`, `book-open-text`, `file-text`, `hourglass-medium`, `seal-check` |
| 科技 / 算力 / 架构基准 | `cpu`, `stack`, `gauge`, `lightning`, `thermometer-simple`, `code`, `pulse`, `rocket-launch` |
| 通用商业 / 产品发布 | `compass`, `sparkle`, `chart-line-up`, `shield-check`, `target`, `users-three` |

---

## 4. 图片自然融入（消除“硬贴图感”）

使用 `image_pipeline.py select`（默认 `edge_fade=True`）后，图片已具备：
- 与画布背景色协同的微调色（6% 氛围融合 + 柔和对比度）；
- 基于 cubic smoothstep 的 `safe_zone` 渐变压暗/提亮保护区；
- 四周平滑羽化渐隐至页面背景色。

因此**在 SVG 内摆图时**：
1. **分栏/半幅插图**：优先去掉 `1px` 四边硬框，让羽化边缘直接融入纸张或深色画布，只在图片角落用细 `L` 角标或极简 `FIG. 01` 图注轻轻定锚（放进 `data-pptx-role="decoration"`）。
2. **全幅背景图**：放进 `<g id="backdrop" data-pptx-role="decoration" data-pptx-bounds="0 0 1280 720">`，配合安全区文字即可获得零缝隙融合。
3. **严格等比**：`<image width height>` 必须与导出 PNG 的真实纵横比一致，并保持 `preserveAspectRatio="xMidYMid slice"`。

---

## 5. 透明底装饰素材（`kind: "cutout"`）

抠图素材是“道具”，不是内容：它负责给页面加景深与记忆点，永远不承载信息。

### 5.1 写提示词

- 只描述**一个**主体和材质，例如 `frosted glass torus with soft teal inner glow`、`three translucent ribbon swooshes in warm terracotta`、`small ceramic plant pot with eucalyptus sprigs`；
- 颜色交给流水线（自动注入 `palette.accent` / `palette.muted`），不要写背景色；透明底约束段落也由流水线自动追加；
- 风格与 deck 一致：编辑风用纸、陶瓷、植物、黄铜；科技风用玻璃、金属、发光体、几何体。

### 5.2 摆放配方

| 配方 | 做法 | 建议尺寸 / 不透明度 |
|---|---|---|
| 角落点缀 | 物件压在页面角落、约 1/4 出血到画布外 | 短边 160–260px，`opacity` 1 |
| 标题背后衬底 | 大号光斑/流体形状放在标题后方 | 宽 520–760px，`opacity` 0.18–0.35 |
| 卡片上方悬浮 | 玻璃物件压在卡片右上角，与卡片投影同方向 | 短边 90–140px，`opacity` 1，不压卡片内文字 |
| 数字旁陪衬 | 大数字右侧放一个语义相关的小物件 | 与数字字高相当 |

### 5.3 SVG 写法

```xml
<g id="decor-orb" data-pptx-role="decoration" data-pptx-bounds="1010 40 230 230">
  <image href="../images/glass-orb.png" x="1010" y="40" width="230" height="230"
         preserveAspectRatio="xMidYMid meet" />
</g>
```

- 抠图用 `preserveAspectRatio="xMidYMid meet"`，宽高比严格等于 `select` 回报的 PNG 尺寸（`CUTOUT_ASPECT_MISMATCH`）；
- 降低不透明度时把 `opacity` 写在 `<image>` 上，不要写在 `<g>` 上（引擎会对组级透明度报保真度警告）；
- 不加边框、不加 `feDropShadow`（素材自带光影，再加阴影会出现矩形阴影）；
- 每页 ≤2 个；同一 deck 的物件材质与光源方向保持一致。

