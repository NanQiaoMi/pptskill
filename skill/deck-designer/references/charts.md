# 图表工具箱（`scripts/chart_kit.py`）

图表的坐标由脚本计算，不要手写。你只决定三件事：用哪种图、突出哪一项、标题说什么。

## 1. 用法

```bash
CK="$SKILL_DIR/scripts/chart_kit.py"
$PY "$CK" suggest-charts "$DECK/charts/03_sales.json"          # 推荐前 2 种图并说明理由
$PY "$CK" render "$DECK/charts/03_sales.json" --style "$DECK/style.json" \
    --into "$DECK/svg_output/03_sales.svg"                     # 写入页面；同 id 的旧图会被替换
```

改数据或换图型后重跑 `render`，不要改生成的 SVG。报错会说明原因和改法，例如项目太多、标签放不下、合计对不上。
`warning:` 不阻断，但要处理或说明理由。

## 2. 数据格式

```json
{
  "type": "bar",
  "id": "sales-chart",
  "box": [468, 176, 748, 400],
  "title": "Q3 渠道营收（万元）",
  "focus": "外卖",
  "categories": ["堂食", "外卖", "企业团购"],
  "series": [{"name": "Q3", "values": ["8,120", "6,350", "720"]}]
}
```

- `id`：只能是 `chart` 或以 `-chart` 结尾，并与分镜 `motion.units[].id` 一致。
- `box`：`[x, y, 宽, 高]`，图表连同标签都在框内，照抄成 `data-pptx-bounds`。
- `values`：**用字符串照抄原文写法**（`"6,350"`、`"+31.5%"`），图上原样显示，`FACT_TRACE` 才能对上。
- `title`：写指标名和单位；结论写在页面标题里，不写在这里。
- `focus`：一个类别名或系列名，就是证明页面标题的那一项。只有它用强调色，其余退为中性色。

| 可选字段 | 适用 | 作用 |
|---|---|---|
| `target` / `average`：`{"value", "label"}` | `bar` `column` `line` | 目标线或均值线，二选一 |
| `notes`：`{"title", "values"}` | `bar` | 右侧附注列，如同比 |
| `callout`：`{"at", "text"}` | `line` | 给重点线上的一个点加短注释 |
| `area`：`true` | `line` | 重点线下方填充 |
| `axis_min`：`"30"` | `line` `slope` `dumbbell` | 轴不从 0 开始；图上自动写明起点 |
| `totals`：`["去年", "今年"]` | `waterfall` | 哪几根是总量，默认首尾 |

## 3. 选哪种图

| 图型 | 回答的问题 | 数据要求 |
|---|---|---|
| `bar` 横条 | 谁多谁少 | 1 个系列，≤ 10 项；名称可以较长 |
| `column` 柱状 | 几期或几项的量，有没有过线 | 1 个系列，≤ 12 项；名称要短 |
| `line` 折线 | 走势和转折 | ≥ 3 个时间点，≤ 5 条线；缺失值写 `null`，线会断开 |
| `slope` 斜率 | 前后两个时点谁升谁降 | 正好 2 个类别，≤ 7 个系列 |
| `dumbbell` 哑铃 | 每一项的前后或双方差距 | 正好 2 个系列，≤ 9 项 |
| `waterfall` 瀑布 | 总量是怎么变过来的 | 首项为总量；各步相加必须等于终点 |
| `stacked` 100% 堆叠条 | 结构占比 | 2–5 个部分，合计 100% |
| `small-multiples` 小图阵列 | 多个对象各自的走势 | 2–12 个系列，≥ 3 个点；共用刻度 |

一个数字配一句话，用 `type-art` 比画图更有力。只有一两个数时不要硬画图。

## 4. 已经由脚本保证的事

- 长度与数值成比例；长度类图表一律从 0 开始，写 `axis_min` 会被拒绝。
- 数值直接标在图上，没有图例框；标签挤在一起时自动错开。
- 配色、线宽、圆角、网格线按各旗舰风格 DNA 第 7 节；品牌改色后跟随 `style.json` 的 `accent`。
- 输出只含呈现属性，字号 ≥ 18px，不需要改 `vendor/`。

## 5. 仍要你判断的事

- 页面标题是否真的被这张图证明。例如中间有一个月下降，就不能写"连续六个月回升"。
- `cn-launch-stage` 每图最多 4 项（超出会提醒），旁边要配主倍数大数字。
- `swiss-data` 每张数据页左下角要写来源和口径。

## 页面里的分组

`render --into` 写入的不是一个组，而是「框架 + 每一项」的几个根组：`<id>`（标题、列名）、`<id>-r1`（横向的一行）、`<id>-c1`（一根柱子）、`<id>-p1`（一格小图）、`<id>-ref`（参考线），重点项带 `-focus`。它们供动画逐项播放，不要改名或合并；分镜的 `motion.units` 只写 `<id>`。折线和斜率图仍是一个组。重跑 `render` 会整体替换。

## 6. 导出可编辑图表（`--native-charts`）

默认导出的图表是一组形状，外观最稳，但不能改数据。用户说"我要自己改数字"时，再多导一份：

```bash
$PY "$SKILL_DIR/scripts/engine.py" export "$DECK" --native-charts   # exports/<deck>_native_charts.pptx
```

这一份里能转换的图在 PowerPoint 中可以右键"编辑数据"（先点一下组，再点图）。页面、`animations.json` 和默认导出都不变。

| 图型 | 结果 |
|---|---|
| `bar` `column` `line` `slope` `stacked` | 一张原生图表 |
| `small-multiples` | 每个小图各一张，共用刻度 |
| `dumbbell` `waterfall` | 保留形状版：PowerPoint 没有哑铃图；瀑布图的标签不能跟着数据变 |

- 只转换**与 `<deck>/charts/*.json` 完全对得上**的图。手绘的图、改过数据没重跑 `render` 的图会保留形状版，命令输出写明原因。
- 标题、附注列、参考线、注释是图旁的普通文字，**不会跟着数据变**。命令会逐条列出"改数据后要手动改"的内容，转告用户。
- 与形状版的差别：重点类别名不加粗；没有线下方的淡色填充；圆角和渐变变成直角纯色；图表整体入场，不逐项播放。
- macOS 快速预览不显示这些图（它不支持组内图表），要用 PowerPoint 打开。发给别人看用默认那一份。
