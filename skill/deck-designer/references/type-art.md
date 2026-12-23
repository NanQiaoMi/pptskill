# 文字画面工具箱（`scripts/type_kit.py`）

引语、观点、章节页没有东西可画时，让文字本身成为画面。全部是可编辑文字，不转图片、不转轮廓。

## 1. 用法

```bash
TK="$SKILL_DIR/scripts/type_kit.py"
$PY "$TK" render "$DECK/diagrams/05_quote.json" --style "$DECK/style.json" \
    --into "$DECK/svg_output/05_quote.svg"
```

```json
{"recipe": "contrast", "id": "type-art", "word": "少即是快", "focus": "快", "text": "砍掉一半功能以后，新人第一天就能独立上手"}
```

- `word` 是画面，`text` 是它服务的那句话，`note` 是出处或补充小字。`id` 只能是 `type-art` 或以 `-type` 结尾。
- 它占满整页，页面里只保留背景和页脚。先从页面删掉原来的标题组，再把这个 `id` 写进分镜。

## 2. 四种做法

| `recipe` | 画面 | 适合 | `word` |
|---|---|---|---|
| `crop` | 大字站在色块后面，底部被遮掉约两成 | 章节页、一个字的观点 | 1–4 个汉字 |
| `contrast` | 关键词很大，正文很小；`focus` 指定其中哪几个字用强调色 | 观点页 | 短语，字号须 ≥ 130px |
| `vertical` | 竖排标题，从右往左读 | 人文、文化、品牌故事 | 最多 3 列、每列 8 个汉字，在标点处分列 |
| `glyph` | 一个标点或数字做主视觉 | 引语用 `“`，提问用 `?`，数据用 `72%` | `“` `?` `!` `&` 或数字加单位 |

- 一套演示最多 2 页，且不要连着用；同一种做法不重复。
- `crop` 不把字推出画布：引擎不接受出界的文字。
- `vertical` 导出时每列合成一个竖排文本框，在 PowerPoint 里直接改字；标题若做逐字动画则不合并。`swiss-data` 用它会给出提醒。
- 数字必须来自材料，`FACT_TRACE` 照常检查。
