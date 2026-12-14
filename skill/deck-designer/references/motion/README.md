# 动态语言（Motion Languages）

这份目录把「动效品味」写成数据，而不是写死在代码里。分镜只声明每个元素在页面里的**角色**；`motion_compile.py` 再按选定的动态语言，把角色翻译成 `ppt-master` 能识别的原生效果、时长、延迟与转场。换一套语言时，页面 SVG 和分镜内容都不需要重画。

## 1. 四个角色：先决定谁重要，再决定怎么动

| 角色 | 用途 | 同页数量建议 | Apple | Material 3 | Claude |
|---|---|---|---|---|---|
| `hero` | 全页唯一主角：核心数字、主张、封面标题 | 最多 1 个 | `entrance_faded_zoom` · 0.6s · 强减速 | `entrance_rise_up` · 0.4s · 加速后减速 | `entrance_fade` · 0.8s · 轻减速 |
| `secondary` | 支撑主句的证据、副标题、关键说明 | 1–2 个 | `entrance_fade` · 0.5s | `entrance_fade` · 0.32s | `entrance_fade` · 0.7s |
| `supporting` | 标签、注脚、辅助信息、图表标签 | 0–3 个 | `entrance_fade` · 0.4s | `entrance_fade` · 0.28s | `entrance_fade` · 0.6s |
| `decor` | 纯装饰线、底纹、氛围块 | 不限 | 不动 | 不动 | 不动 |

**纪律比效果更重要：**

- 一页只能有一个 `hero`。两个主角等于没有主角。
- 装饰永远保持静态。`decor` 不会写入 `animations.json` 的 `groups`，否则观众会先看到装饰在动、内容还没出现。
- 页面里没有必要的元素就不要给它动画。动效的任务是建立阅读顺序，不是给每个元素发一次出场券。
- 同一份 deck 只用一套动态语言。`style.json` 与 `storyboard.json` 的 `motion_language` 必须一致；显式覆盖只用于对比测试。

## 2. 错峰（stagger）：重叠，而不是排队

所有语言都采用「第 1 个元素自动开场，后续元素与之重叠」的节拍：

1. 按 `hierarchy` 排序后的第 1 个动画行使用 `trigger: "after-previous"`、`delay: 0.0`。它在页面转场结束后自动开始，观众不需要点击。
2. 第 `k` 个动画行（`k >= 2`）使用 `trigger: "with-previous"`、`delay: (k - 1) * stagger`。
3. 因此 Apple 的 0.09s 错峰会得到 `0.00s → 0.09s → 0.18s …` 的平滑重叠，而不是「等上一个完全播完再播下一个」。

```
标题   ██████████            entrance_faded_zoom 0.60s  (after-previous, 0.00s)
副标题      █████████         entrance_fade       0.50s  (with-previous, 0.09s)
标签           ████████       entrance_fade       0.40s  (with-previous, 0.18s)
```

如果元素没有出现在 `hierarchy` 中，编译器会把它按 `motion.units` 的声明顺序追加到末尾，并给出一条提示。提示不是错误，但通常意味着分镜的阅读顺序没有写完整。

## 3. 确定性 Morph：`!!<key>` 是共享身份

Morph 不是「看起来像」的自动猜测，而是显式配对。分镜用 `morph_to_next` 指定哪些元素延续到下一页：

```json
"morph_to_next": {
  "headline": "hero-number"
}
```

也可以写完整形式，指定共享键与目标组：

```json
"morph_to_next": {
  "headline": {"key": "hero-number", "to": "hero-metric"}
}
```

编译后，下一页会得到：

```json
"transition": {"effect": "morph", "duration": 0.8},
"morph": {
  "from": "02_problem",
  "pairs": {
    "hero-number": {"from": "headline", "to": "hero-metric"}
  }
}
```

导出时，两端形状会被命名为 `!!hero-number`。**键必须稳定、唯一、可读**，例如 `!!hero-number`、`!!product-shot`、`!!section-label`；不要用页码或随机数，否则下一次重编译就配不上。

三条硬规则：

1. 只能在相邻页之间配对。`morph_to_next` 在最后一页出现会直接报错。
2. 源组与目标组都必须是 SVG 的**直接根** `<g id="…">`，不能藏在别的组里。
3. 同一页的一个组不能同时承担两个 Morph 键；否则 PowerPoint 无法判断它该跟谁走。

## 4. 软件降级：Morph 只在 PowerPoint 里可靠

`brief.delivery.software` 是交付环境。编译器按以下规则处理：

- 以 `PowerPoint` 开头（不区分大小写）：保留 Morph。
- `Keynote`、`WPS`、`Other` 等：把目标页的 Morph 自动降级为 `transition.default`（通常是 `fade`），省略 `morph` 配对，并在 `CompileResult.warnings` 中记录原因。

这不是失败，而是有意的保守策略。Keynote / WPS 对 `p14:morph` 的支持不完整，强行导出会让共享元素跳动或直接消失。降级后仍然保留入场动画与转场节奏，只是不再承诺「同一条线从上一页长到下一页」。

> 浏览器预演页会尽量模拟 Morph 补间，但它只是审片工具。最终仍以装有 PowerPoint 365 的机器上的播放结果为准。

## 5. 三套语言怎么选

| 语言 | 气质 | 适合 | 不适合 |
|---|---|---|---|
| `apple.json` | 发布会式克制、慢减速、元素轻轻放大落位 | 产品发布、品牌提案、封面与关键数字 | 信息密度高、需要快速翻页的培训材料 |
| `material.json` | 轻快、短促、方向明确，强调「响应」 | 产品演示、UI/系统说明、流程与功能页 | 需要长时间停顿的叙事或高端品牌片 |
| `claude.json` | 编辑式留白、长淡入、慢错峰 | 研究报告、观点长文、需要阅读节奏的提案 | 15 页以内、每页都要抢注意力的路演 |

选择时先问三个问题：

1. **观众是看还是听？** 主讲人控场、观众听讲解，选 Apple 或 Claude；观众自己读，Material 更利落。
2. **页面之间有没有真正延续的元素？** 有共享的元素/容器，Apple 或 Material 的 Morph 值得用；只是章节切换，Claude 的 fade 更稳。
3. **整份 deck 的节奏是什么？** 开场强、正文稳、收尾慢。不要让每一页都用同一种强转场；连续 3 页以上强转场会被编译器警告。

## 6. 数据文件与命令

本目录的三份 JSON 是唯一的效果来源：

```
references/motion/apple.json
references/motion/material.json
references/motion/claude.json
```

所有效果键都来自 `ppt-master v6.11.0` 的原生效果注册表（`pptx_animation_presets.json`），并且 `accelerate + decelerate <= 1.0`。

```bash
# 校验三份动态语言
python scripts/validate.py motion references/motion --json

# 用指定语言编译整套 deck
python scripts/motion_compile.py work/my-deck --motion apple

# 生成 G3 动画与 Morph 预演页
python scripts/preview_motion.py work/my-deck
```

改语言参数时，只改 JSON，不要改编译器里的效果字符串。这样下一套语言仍然可以复用同一套编译与审片流程。
