# evals/ — M12 评测集与基线

用来证明 M12（内容智能）的改动让生成效果**整体**变好，而不是只在某一份 deck 上变好。计划见 `docs/m12-content-intelligence-plan.md`。

## 目录

```text
evals/
├── cases/<id>/input.md     # 自写虚构材料（无真实公司、人名、数据）
├── cases/<id>/case.json    # brief（含 must_keep 真值）、内容形状重点、是否完整渲染
├── run_eval.py             # init / score / freeze / report / compare / blind
├── cold_start.py           # kit / packet / tally：冷启动验收
├── report.md               # M12 新旧对比结论（PR F）
├── m12/                    # M12 新流程的冻结结果，结构同 baseline/
└── baseline/               # M12 之前的流程跑出的基线（PR A 冻结）
    ├── <id>/               # brief / outline / style / storyboard / metrics.json [+ svg_output / contact_sheet / 评审]
    ├── summary.json
    └── report.md
```

## 6 个案例

| ID | 类型 | 主要考验 | 完整渲染 |
|---|---|---|---|
| `ops-review` | 季度经营复盘 | 数字强调、图表、事实保真 | 是 |
| `essay` | 观点长文 | 引语、留白、编辑气质 | 是 |
| `training` | 操作培训 | 流程/时间线原型匹配 | 否 |
| `launch` | 产品发布 | 揭示节奏、大字报 | 否 |
| `case-study` | 客户案例 | 前后对比、证言 | 否 |
| `meeting-notes` | 杂乱会议纪要 | 抗噪：能否提炼出主张 | 否 |

## 跑一个案例

```bash
.venv/bin/python evals/run_eval.py init ops-review          # → work/eval-ops-review/（ingest + brief.json）
# 按 SKILL.md 正常走：outline → style → storyboard →（完整渲染时）SVG / lint / snapshot / 视觉评审第 1 轮
.venv/bin/python evals/run_eval.py score work/eval-ops-review
.venv/bin/python evals/run_eval.py freeze work/eval-ops-review --out evals/<run-name>
.venv/bin/python evals/run_eval.py report evals/<run-name>
.venv/bin/python evals/run_eval.py compare evals/baseline evals/<run-name>
.venv/bin/python evals/run_eval.py blind evals/baseline evals/<run-name> --out work/<run-name>-blind
```

deck 目录不叫 `eval-<id>` 时，`score` / `freeze` 要加 `--case <id>`。

`blind` 生成不标新旧、左右随机的 `blind.html`，答案单独写进 `blind_key.json`。两边都有触点表时比画面，否则只比逐页文案。加 `--visual-only` 只留两边都有画面的材料。

## 冷启动验收

`cold_start.py` 用来回答：换一个什么都不知道的新会话，只靠 Skill 能做到什么水平。

```bash
# 1. 在仓库外准备一个文件夹：材料、需求、Skill 和工具，没有旧稿、分数和开发记录
.venv/bin/python evals/cold_start.py kit training --out ~/deck-cold/training
#    在那个文件夹里开新会话，只说一句：“请按 TASK.md 完成。”

# 2. 做好后打包给另一个会话打分：文件夹名随机，看不出新旧
.venv/bin/python evals/cold_start.py packet PR-F=evals/m12 检查点=<检查点目录> 冷启动:training="$HOME"/deck-cold/training/work/deck --out ~/deck-cold/judge-1
#    打分会话只打开 judge-1/judge/，按 README.md 填 scores.json；key.json 是答案，不给它看

# 3. 对回名字，检查是否达标（没达标时退出码为 1）
.venv/bin/python evals/cold_start.py tally ~/deck-cold/judge-1
```

- 只想看内容判断时，`kit` 加 `--until storyboard`：做到分镜就停，不画页面。
- 打的是**第一轮**画面：新会话在评审和返工之前留一份 `first_round/`，与旧结果口径一致。
- 评分表没填完、分数不是 1–5 的整数、没写看到了什么，都不出结果。
- 目标：首轮均分 ≥ 4.4；视觉载体和留白 ≥ 4.0；任一维度比 PR F 低不超过 0.1；比检查点低不超过 0.15；编造数字、漏掉必留事实、lint 错误都是 0。

## 指标口径

| 指标 | 含义 | 说明 |
|---|---|---|
| `must_keep` 覆盖 | brief 的必留事实是否出现在页面上 | 条目内数字全部出现，且中文二元组重合 ≥ 50% |
| 数字可追溯 | 页面上的数字能否在 `input.md` 找到 | 忽略页码、`01` 式序号与一位整数；有 SVG 时看 SVG，否则看分镜文案 |
| 版式不合身 | 原型与内容形状的粗略冲突 | 例如无数字的 `big-kpi`、不是 3 项的 `three-pillar`；M12.2 会换成正式规则 |
| 原型多样性 | 去重原型数 / 页数 | |
| 超长标题 | 大纲页标题 > 26 个 CJK 等效字 | |
| lint 错/警 | `deck_lint` 结果 | 仅完整渲染案例 |
| 评审均分 | **第 1 轮**视觉评审 deck 均分 | 基线与新版都只取第 1 轮、不返工，比较"第一次就画对"的能力 |

这些都是启发式代理指标：绝对值粗糙，但新旧两版用同一把尺子，差值有意义。最终以用户盲评为准。

## 基线结论（2026-12-15，commit 前流程）

- 结构类指标接近满分：must_keep 全覆盖、无超长标题、粗略"版式不合身"为 0。
  这说明现有规则管住了"别漏、别乱"。M12 的提升空间不在这里，而在第一轮的审美质量和事实保真。
- 数字追溯抓到 2 处原文没有的数字：
  - `launch` 封面编了年份"2026"；
  - `case-study` 封面写了"16 周"，是两期工期相加的推导值，没有标注为推导。
- 第 1 轮视觉评审未通过：`ops-review` 4.04，`essay` 4.02，门槛是 4.2。
  - 失分集中在"两栏/三栏等权、没有主角""同构页重复""纯排版页缺少视觉载体"。
  - 这正是 M12.3（主角与强调）和 M12.4（设计意图）要解决的问题。

## 公平性说明

- 基线由 Claude 按 M12 之前的 SKILL 流程产出；作者已知 M12 计划，存在偏差风险。
  对策：最终以用户的新旧盲评为准，不只看自评分。
- 风格按 `style-presets/README.md` 的"最适合"列选定，模拟 G2：
  - `ops-review`、`meeting-notes`：swiss-data；
  - `essay`、`case-study`：editorial-magazine；
  - `training`：keynote-apple；
  - `launch`：cn-launch-stage。
- 两份完整渲染都**不生图**（纯排版），新版评测须保持同样条件。
- 视觉评审由模型给分，会偏高。评审均分只作参考，盲评才是验收依据。
