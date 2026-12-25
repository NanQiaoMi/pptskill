# M19 设计规范补充：依据、做法与误报

2026-12-25。调研了八块（字体与中文排版、网格、层级、色觉、图表、图标、动效、演示场景），并在 418 页现有页面（范例 224 + 实测 194）上量过。

## 已经加进自动检查的

| 检查 | 依据 | 现有页面命中 |
|---|---|---|
| `LINE_BREAK`：标点不放行首、前引号不留行尾、数字不拆行、末行不剩一个字 | [W3C 中文排版需求](https://www.w3.org/TR/clreq/) | 0 页，用来防退步 |
| `COLOUR_ONLY_KEY`：“红的是……”要有颜色之外的第二线索 | [WCAG 1.4.1](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html)、[Okabe 与 Ito](https://jfly.uni-koeln.de/color/) | 6 页，看图后 3 页是真问题、1 页较轻、2 页偏严（咖啡杯的浅棕与薄荷绿） |
| `VENUE_FONT_SIZE`：会议室 24 / 22px，大会场 32 / 28px | [微软 PowerPoint 无障碍指南](https://support.microsoft.com/en-us/accessibility/powerpoint/make-your-powerpoint-presentations-accessible-to-people-with-disabilities)（18pt = 24px）、[AVIXA 观看距离](https://www.avixa.org/resources/display-image-size-calculators/learn-more-about-display-size) | 只在 `brief.delivery.venue` 写了 `room` / `hall` 时检查 |

颜色检查只比较每种颜色面积最大的那一档，高光和小道具不算；限值（色差 CIEDE2000 小于 12、亮度对比小于 3）来自这批页面，不是标准。

彩窗的 `big-kpi` 因此改过：没换的灰玻璃加了裂纹。`evals/m14` 的 3 页是历史结果，保留原样。

## 统一的数字

每行 28 字、图注 16px、正文写作目标 22px（自动检查到 20px 才提醒，因为它分不清正文和标签）、读图说明 22px。

## 量过但不做自动检查的

- 图形对底色一律 3:1：命中 140 页，多数看得清。
- 左边缘差 1–8px：命中 30 页，看过的多是有意对齐大数字的可见边。
- 末行 2–3 个字：命中 2 页，都可以接受。

## 还没做

1. 导出时给每页写真标题、给图写替代文字、填文档标题：现在读屏用户分不清页面。画面不变，但必须在 PowerPoint 和 Keynote 里真机试过再合入。
2. “减弱动态”的导出选项：用淡入代替位移和缩放。
3. 条形按大小排、不从 0 开始要写理由。
