# 风格预设库

这里保存 `deck-designer` 的首批 8 套精选风格。每份 JSON 都是一份完整的 `style.json` 候选稿，可以直接进入 G2 样稿流程，也可以在选定后复制为 `<deck>/style.json`。

风格只解决「看起来是谁」，不替代叙事结构和逐页版式。选择前先完成 `outline.md`，否则样稿会漂亮但没有内容。

## 1. 预设索引

| 文件 | 名称 | ppt-master `visual_style` | `mode` | 动态语言 | 最适合 |
|---|---|---|---|---|---|
| `swiss-minimal.json` | 瑞士极简 | `swiss-minimal` | `pyramid` | `apple` | 战略汇报、经营分析、结论先行 |
| `warm-editorial.json` | 暖色编辑 | `editorial` | `narrative` | `claude` | 品牌故事、观点长文、人物叙事 |
| `dark-tech.json` | 深色科技 | `dark-tech` | `showcase` | `apple` | 产品发布、技术方案、平台能力 |
| `soft-modern.json` | 柔和现代 | `soft-rounded` | `instructional` | `material` | 培训、上手教程、产品说明 |
| `photo-magazine.json` | 杂志大图 | `photo-editorial` | `showcase` | `apple` | 品牌发布、视觉提案、人物故事 |
| `academic-clarity.json` | 学术清爽 | `data-journalism` | `pyramid` | `claude` | 研究报告、数据复盘、政策解读 |
| `keynote-launch.json` | 发布会揭幕 | `glassmorphism` | `showcase` | `apple` | 新品揭幕、主题演讲、愿景发布 |
| `warm-humanist.json` | 温暖人文 | `ink-notes` | `narrative` | `claude` | 文化、教育、价值观与长期主义 |

## 2. 怎么选 3 个候选

G2 只给 3 个候选，避免把选择变成逛画廊。推荐组合：

1. **稳妥主选**：最贴合 `brief.purpose` 和受众预期的一套，例如经营汇报选 `swiss-minimal` 或 `academic-clarity`。
2. **表达型备选**：能强化叙事气质的一套，例如发布会加 `keynote-launch`，品牌故事加 `warm-editorial`。
3. **反差候选**：有意拉开距离的一套，用来确认「不要太安全」是不是用户真正想要的。反差仍要满足可读性和品牌约束。

选择时优先看三件事：

- 内容密度是否撑得住：`photo-magazine` 和 `keynote-launch` 需要少而重的页面，信息密集的 deck 不要硬套。
- 交付场景是否匹配：会议室投影优先高对比、低装饰；阅读型 PDF 可以接受更细的线条和更小的字。
- 动态语言是否一致：风格 JSON 的 `motion_language` 是推荐值，最终 `style.json` 与 `storyboard.motion_language` 必须一致。

## 3. 参考图提取规范

用户给参考图时，不要照抄品牌资产，也不要凭印象写颜色。按下面的顺序提取，输出结构与预设完全相同的一条 `style.json`。

### 3.1 先看结构，再看颜色

1. **画布与留白**：判断是满幅、窄边距还是大留白；记录内容区大约占画布的比例。
2. **网格与对齐**：判断是严格 12 栏、报刊多栏、居中舞台还是自由拼贴；观察标题、正文、图注的基线关系。
3. **形状语言**：记录直角/圆角、线宽、是否有卡片、阴影、描边、色块和装饰线。
4. **层级**：数一数一页最多出现几级字号；记录标题与正文的比例，不要只记录绝对字号。
5. **图像方向**：记录题材、色调、裁切方式、主体位置、是否满幅、是否留文字安全区。
6. **动态气质**：从参考图的静态线索推断节奏——是快速、克制、还是有停顿感；不要从单张图推断复杂动画。

### 3.2 提取色板

至少提取 6 个角色，并全部写成大写 6 位 `#RRGGBB`：

| 角色 | 取色规则 |
|---|---|
| `bg` | 页面最大面积的底色，不要取白色文字 |
| `text` | 最主要正文/标题的颜色，必须与 `bg` 达到 4.5:1 |
| `muted` | 次级说明、图注、页码；与 `bg` 至少 3.0:1 |
| `accent` | 品牌强调色或参考图里最醒目的单一色；不要选多个强调色 |
| `surface` | 卡片、面板或图片容器的颜色；无卡片时可取比 `bg` 略亮/略暗的一档 |
| `border` | 分隔线、描边颜色；通常比 `surface` 深一档，不要用来承载正文 |

如果参考图有渐变，先取渐变两端和中间调，选一个能代表整体气质的实色作为 `bg` 或 `surface`；渐变本身留给 ppt-master 的视觉效果处理，不写进色板。

### 3.3 映射字体与风格 ID

- 参考图的字体只提取「气质」：高对比衬线、几何无衬线、窄体、手写感、等宽。最终必须换成 PowerPoint 安全字体：
  - 西文：`Segoe UI`、`Arial`、`Calibri`、`Cambria`、`Georgia`、`Times New Roman`、`Trebuchet MS`、`Verdana`、`Consolas`
  - 中文：`Microsoft YaHei`、`SimSun`、`KaiTi`
- 不要把 `PingFang SC`、`Helvetica Neue`、`Inter`、`SF Pro` 写进 `type.latin` / `type.cjk`。这些字体在 macOS 预览好看，但导出到 Windows PowerPoint 会回退甚至触发移植性警告。浏览器对比页可以在 CSS 里补本地字体回退，但 SVG 根节点只能用安全字体栈。
- 从参考图的结构选 `engine.visual_style`，不要从主题内容选。常用映射：
  - 严格网格 + 细线 + 大留白 → `swiss-minimal`
  - 纸张底 + 衬线 + 多栏 → `editorial`
  - 深色面板 + 冷色高光 → `dark-tech`
  - 大圆角卡片 + 柔和色块 → `soft-rounded`
  - 满幅摄影 + 窄边条 → `photo-editorial`
  - 图表 + 图注 + 细网格 → `data-journalism`
  - 深色舞台 + 玻璃卡片 + 居中主角 → `glassmorphism`
  - 手绘线 + 暖纸色 + 衬线/KaiTi → `ink-notes`
- `mode` 按叙事方式选：结论先行 `pyramid`，故事推进 `narrative`，教学 `instructional`，发布/展示 `showcase`，进展同步 `briefing`。

### 3.4 写自定义 JSON

以任一预设为模板，至少保留以下字段：

```json
{
  "name": "参考图风格",
  "description": "从参考图提取的暖灰编辑风",
  "preset": "custom-editorial",
  "engine": {"visual_style": "editorial", "mode": "narrative"},
  "palette": {
    "bg": "#F4F0E9",
    "text": "#1C1A17",
    "muted": "#625B53",
    "accent": "#A84525",
    "surface": "#FFFCF7",
    "border": "#DCD3C6"
  },
  "type": {
    "latin": "Georgia",
    "cjk": "SimSun",
    "title_weight": "normal",
    "scale": 1.36,
    "body_px": 25
  },
  "shape_language": "衬线标题、细分隔线、不对称两栏",
  "image_direction": "暖调纪实摄影，主体偏右，左侧留文字区",
  "motion_language": "claude",
  "reference_images": ["references/customer-board.jpg"]
}
```

提取完成后必须校验，而不是「看起来差不多」：

```bash
python skill/deck-designer/scripts/validate.py style my-style.json
```

硬性门槛：

- `text` vs `bg` ≥ 4.5:1
- `text` vs `surface` ≥ 4.5:1（写了 `surface` 时）
- `muted` vs `bg` ≥ 3.0:1
- 所有颜色是大写 6 位 `#RRGGBB`
- `type.scale` 在 1.1–1.8，`type.body_px` 在 14–36
- 字体在 PPT 安全列表中，且最多 1 个西文 + 1 个中文主字体

## 4. G2 样稿与落盘

用 `style_samples.py` 生成 3 套并排样稿：

```bash
python skill/deck-designer/scripts/style_samples.py work/my-deck \
  --presets swiss-minimal,warm-editorial,dark-tech
```

浏览器打开 `work/my-deck/style_samples/index.html`。确认后：

```bash
python skill/deck-designer/scripts/style_samples.py work/my-deck --select 2
```

脚本会写 `work/my-deck/style.json` 并再次调用 `validate.py`。不要把未校验的自定义色板直接交给分镜阶段；样式层的错误会在每一页 SVG 里被放大。

## 5. 边界

- 预设只学习设计原则，不复制任何品牌的商标、图标、专有字体或独特版式资产。
- 参考图只用于提取色板、字体气质、密度和构图规则；不要直接把参考图当页面背景使用，除非用户明确拥有版权并同意。
- 同一份 deck 只用一套风格与一套动态语言。混用会让整份演示失去节奏。
