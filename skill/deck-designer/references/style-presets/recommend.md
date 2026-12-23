# 内容驱动的风格推荐（M12.4）

阶段 ④ 生成样稿前，`style_samples.py` 会读取 `brief.json` 与 `content_map.json`，
给 6 套旗舰风格打分，默认只为前 3 名生成样稿，并把第 1 名标为「按内容推荐」。
推荐只是排序加理由：用户仍可以任选，也可以用 `--presets` 指定候选。

```bash
$PY "$SKILL_DIR/scripts/style_samples.py" "$DECK" --recommend   # 只看排名与理由
$PY "$SKILL_DIR/scripts/style_samples.py" "$DECK"               # 生成前 3 名样稿
```

## 打分规则

每命中一条信号，就把表中的分数加到对应风格上；空格表示 0 分。同分时按
keynote-apple → editorial-magazine → swiss-data → cn-launch-stage → ink-space → riso-duotone 的顺序排。
信号定义在 `scripts/style_recommend.py` 的 `RULES`，每套风格的分数写在各自预设的 `kit.recommend`；下表由 `style_recommend.py --table` 生成，
测试会检查两者一致。

| 信号 | `keynote-apple` | `editorial-magazine` | `swiss-data` | `cn-launch-stage` | `ink-space` | `riso-duotone` |
|---|---|---|---|---|---|---|
| 用途是经营复盘 / 进展汇报 | +1 |  | +3 |  | -3 | -3 |
| 用途是产品发布 | +2 |  |  | +3 | -1 | +1.5 |
| 用途是主题演讲 | +2 | +2 |  |  | +1.5 | +0.5 |
| 用途是培训课程 | +3 |  | +1 |  | -1 | +0.5 |
| 用途是客户案例 |  | +3 | +1 |  | +0.5 | -0.5 |
| 用途是融资路演 | +2 |  | +1 | +1 | -2 | -2 |
| 用途是技术分享 | +2 |  | +2 |  | -1 | -0.5 |
| 题材：文化 / 手艺 / 非遗 |  | +1.5 |  |  | +4 |  |
| 题材：社区 / 公益 / 市集 / 活动 |  |  |  |  |  | +4 |
| 对象是年轻人或学生 |  |  |  |  |  | +1.5 |
| 对象是董事会、财务或合规 |  |  |  |  | -3 | -4 |
| 数据密度高（每千字 ≥ 60 个数字） |  |  | +3 |  | -3 | -3 |
| 数据密度中（每千字 30–60 个数字） |  |  | +1.5 |  | -1 | -0.5 |
| 几乎没有数字（每千字 < 10 个） | +1 | +1.5 | -1 |  | +1 | +0.5 |
| 引语占比 ≥ 10% |  | +2 |  |  | +1 |  |
| 阅读型交付（不上台讲） | -1 | +1 | +1.5 | -1.5 |  |  |
| 自动播放 / 视频 | +1 |  |  | +1 |  |  |
| 语气：数据 / 结论 / 克制 / 严谨 |  |  | +1.5 |  |  | -1 |
| 语气：安静 / 思辨 / 留白 / 人情味 |  | +1.5 |  |  | +2 |  |
| 语气：温暖 | +0.5 | +1 |  |  | +0.5 | +1.5 |
| 语气：张力 / 震撼 / 舞台感 |  |  |  | +2 |  | +0.5 |
| 语气：简洁 / 步骤清楚 / 耐心 | +1.5 |  |  |  |  |  |
| 有原文图片或计划生图 | +0.5 | +0.5 |  | +0.5 |  |  |
| 无图可用 |  |  | +0.5 |  | +0.5 | +1 |

信号来源：
- **用途**：`brief.purpose`。
- **题材与对象**：`brief` 的标题、听众、备注，加上 `content_map.deck.thesis`，按关键词命中。
  `ink-space` 和 `riso-duotone` 遇到董事会、财务、合规类材料会扣分，因此不会被主动推荐；用户点名仍可使用。
- **数据密度、引语占比、图像可得性**：`content_map.deck`。数据密度指原文每千字出现的数字个数。
- **交付方式**：`brief.delivery.mode`。
- **语气**：`brief.tone` 的自由文本，加上 `content_map.deck.tone` 的词表值，按关键词命中。

## 校准

基线评测里 6 份材料的风格由人工选定，这张表对 6 份都排出了相同的第 1 名：
- ops-review、meeting-notes：swiss-data；
- essay、case-study：editorial-magazine；
- training：keynote-apple；
- launch：cn-launch-stage。

但这份基线标注本身就是我们自己写的，所以真正的验收标准是 M12 验收时"用户认可推荐的风格 ≥ 5/6"。
调整权重时，先跑 `tests/test_style_intent.py`，确认这 6 份材料的排名没有被无意改变。
