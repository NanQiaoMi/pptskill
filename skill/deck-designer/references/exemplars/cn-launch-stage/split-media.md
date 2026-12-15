# `cn-launch-stage` / `split-media`

- **沟通意图**：示范 `cn-launch-stage` 最具代表性的“左硬核规格 + 右 M8 3D 透明抠图主视觉”舞台构图。
- **网格坐标**：左 6 栏严格对齐 `x=80`（`64×4px` 发光短条 `y=108`、`headline y=136..280`、`body y=304..424`、`1px` 细线 `y=456`、`specs y=456..584`）；右 6 栏 `media` 装饰组（`x=648..1208, y=96..616`）放置径向舞台聚光、径向地面青色反光与 3D SoC 透明抠图 `images/xingheng-chip-cutout.png`（`520×389`，严合原图 `560×419` 纵横比）。
- **字号与字重**：内容区严格 3 档——`48px Black (900)` 两行主标、`36px Black (900)` 两项核心参数、`24px Regular` 正文与参数说明；页脚 `16px Medium`。
- **有效原因**：
  1. 透明抠图由 M8 管线生成原生 RGBA 透明通道并置于 `data-pptx-role="decoration"`，使用 `preserveAspectRatio="xMidYMid meet"`、不加矩形框或 `feDropShadow`；
  2. 芯片下方用径向渐隐 `<radialGradient id="chipFloorGlow">` 替代硬边纯色椭圆，呈现真实舞台地面漫反射光影。
- **禁止照抄（Do NOT copy literally）**：
  - 严禁在深色舞台上贴带白底/灰底矩形框的图片，也不要给透明 PNG 加 SVG 投影滤镜（会产生矩形阴影）；
  - `<image width height>` 必须与裁剪后透明 PNG 的真实宽高比误差 `< 3%`，避免触发 `CUTOUT_ASPECT_MISMATCH`。
