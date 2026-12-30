"""Tests for stage ②b content analysis (content_analyze.py + content_map schema)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

import content_analyze as ca
import validate

REPO_ROOT = Path(__file__).resolve().parents[1]
CASES = REPO_ROOT / "evals" / "cases"
CASE_IDS = ["ops-review", "essay", "training", "launch", "case-study", "meeting-notes"]


def _deck_from_case(tmp_path: Path, case_id: str) -> Path:
    deck = tmp_path / case_id
    (deck / "sources").mkdir(parents=True)
    shutil.copy2(CASES / case_id / "input.md", deck / "sources" / "input.md")
    brief = json.loads((CASES / case_id / "case.json").read_text(encoding="utf-8"))["brief"]
    (deck / "brief.json").write_text(json.dumps(brief, ensure_ascii=False), encoding="utf-8")
    return deck


def _prepass(deck: Path) -> dict:
    assert ca.main(["prepass", str(deck), "--force"]) == 0
    return json.loads((deck / "content_map.json").read_text(encoding="utf-8"))


def _save(deck: Path, data: dict) -> None:
    (deck / "content_map.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------- primitives


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("营收 1.86 亿元，同比 +14.2%", [("1.86 亿元", "1.86", "亿元"), ("+14.2%", "14.2", "%")]),
        ("同比 -6.8%", [("-6.8%", "-6.8", "%")]),
        ("约 1,200 次切换", [("1,200 次", "1200", "次")]),
        ("运营 6 座仓库", [("6 座", "6", "座")]),
        ("01 统一上下文，第 3 步", []),
        ("P99 延迟与 Q3 营收", []),
        ("低 7 个百分点", [("7 个百分点", "7", "个百分点")]),
        # no space after the Chinese character
        ("亏损1,240万元，增长14.2%", [("1,240万元", "1240", "万元"), ("14.2%", "14.2", "%")]),
        ("从34%降到29%", [("34%", "34", "%"), ("29%", "29", "%")]),
        ("堂食-6.8%，第3步", [("-6.8%", "-6.8", "%")]),
    ],
)
def test_extract_numbers(text, expected):
    got = [(n["raw"], n["value"], n["unit"]) for n in ca.extract_numbers(text)]
    assert got == expected


def test_extract_numbers_keeps_clause_context():
    (number,) = ca.extract_numbers("外卖占比首次突破三分之一，外卖单均价 31.6 元，比堂食低")
    assert number["context"] == "外卖单均价 31.6 元"


@pytest.mark.parametrize(
    ("text", "shape"),
    [
        ('老师傅对我说："工具太顺手的时候，手就不思考了。"', "quote"),
        ("30 天复购率从上季度的 34% 降到 29%，是近两年最低点。", "trend"),
        ("外卖单均价 31.6 元，比堂食低 9.4 元。", "comparison"),
        ("复购下降的首要原因是新品太少。", "causal"),
        ("会员数 640 万，本季度新增 52 万。", "quantity"),
        ("灰度发布是一种逐步放量的发布方式。", "definition"),
        ("但我越来越怀疑，这个方向在某些地方走过头了。", "claim"),
    ],
)
def test_classify_shape(text, shape):
    assert ca.classify_shape(text) == shape


def test_parse_blocks_table_list_and_ordinal_paragraphs():
    text = "\n".join(
        [
            "# T",
            "## 三个特征",
            "它有三个特征：",
            "",
            "第一，只在不可逆之前。",
            "",
            "第二，给信息。比只问确定有用。",
            "",
            "第三，熟手可跳过。",
            "",
            "| 指标 | 改造前 | 改造后 |",
            "|---|---|---|",
            "| 错误率 | 1.2% | 0.1% |",
            "",
            "- 甲：周五前出方案",
            "- 乙：下周一上线",
            "- 丙：周五前修复",
        ]
    )
    blocks = ca.parse_blocks(text)
    kinds = [(b.kind, len(b.items)) for b in blocks]
    assert ("list", 3) in kinds  # 第一/第二/第三 merged into one list
    ordinal = next(b for b in blocks if b.kind == "list" and b.items[0].startswith("第一"))
    assert ca._block_shape(ordinal) == "parallel"  # lead mentions 特征
    assert "比只问确定有用" in ordinal.items[1]  # the whole paragraph stays together
    table = next(b for b in blocks if b.kind == "table")
    assert (table.start, table.end) == (11, 13)
    assert ca._block_shape(table) == "comparison"
    assert any(b.kind == "list" and b.items[0].startswith("甲") for b in blocks)


def test_ordinal_words_inside_nouns_do_not_merge_paragraphs():
    blocks = ca.parse_blocks(
        "第三季度总营收 1.86 亿元，同比增长 14.2%，低于年初目标。增长几乎全部来自外卖与小程序渠道。"
        "\n\n第四季度不再新开直营门店，预算转向低效门店改造。"
    )
    assert all(b.kind == "sentence" for b in blocks)
    assert [b.start for b in blocks] == [1, 1, 3]


def test_long_meeting_bullets_become_individual_units():
    bullets = [f"- 第{i}件事说得比较长，" + "具体讨论了很多细节和背景信息，" * 4 for i in range(8)]
    blocks = ca.parse_blocks("\n".join(bullets))
    assert len(blocks) == 8 and all(b.kind == "sentence" for b in blocks)


# ------------------------------------------------------ prepass on eval cases


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_prepass_on_eval_cases_is_valid_and_maps_every_must_keep(tmp_path, case_id):
    deck = _deck_from_case(tmp_path, case_id)
    data = _prepass(deck)
    assert data["status"] == "draft"
    assert validate.validate_data("content_map", data).ok
    result = ca.check_content_map(deck)
    assert result.ok, result.errors
    brief = json.loads((deck / "brief.json").read_text(encoding="utf-8"))
    carried = {i for u in data["units"] for i in u["must_keep"]}
    assert carried == set(range(len(brief["must_keep"])))
    assert (deck / "content_map.md").is_file()


def test_prepass_recognizes_content_shapes(tmp_path):
    shapes = {}
    for case_id in CASE_IDS:
        data = _prepass(_deck_from_case(tmp_path, case_id))
        shapes[case_id] = data["units"]
    ops = shapes["ops-review"]
    assert any(u["shape"] == "trend" and {"34", "29"} <= {n["value"] for n in u["numbers"]} for u in ops)
    assert any(u["shape"] in ("hierarchy", "comparison") and len(u.get("items", [])) == 6 for u in ops)
    essay = shapes["essay"]
    assert sum(1 for u in essay if u["shape"] == "quote") >= 3
    assert any(u["shape"] == "parallel" and len(u.get("items", [])) == 3 for u in essay)
    assert any(u["shape"] == "process" and len(u.get("items", [])) == 5 for u in shapes["training"])
    assert any(u["shape"] == "comparison" and "改造前" in u["excerpt"] for u in shapes["case-study"])
    essay_density = json.loads((tmp_path / "essay" / "content_map.json").read_text())["deck"]["data_density"]
    ops_density = json.loads((tmp_path / "ops-review" / "content_map.json").read_text())["deck"]["data_density"]
    assert ops_density > 10 * essay_density


def test_prepass_refuses_to_overwrite_reviewed_map(tmp_path):
    deck = _deck_from_case(tmp_path, "launch")
    _prepass(deck)
    assert ca.main(["prepass", str(deck)]) == 2


# ----------------------------------------------------------------- validate


def test_validate_catches_edited_excerpt_and_number(tmp_path):
    deck = _deck_from_case(tmp_path, "ops-review")
    data = _prepass(deck)
    unit = next(u for u in data["units"] if u["numbers"])
    unit["excerpt"] = unit["excerpt"].replace(unit["numbers"][0]["raw"], "999")
    unit["numbers"][0]["raw"] = "999 万元"
    unit["must_keep"].append(42)
    _save(deck, data)
    errors = ca.check_content_map(deck).errors
    assert any("not verbatim" in e for e in errors)
    assert any("'999 万元'" in e for e in errors)
    assert any("out of range" in e for e in errors)


def test_validate_schema_rejects_duplicate_ids_and_unknown_source():
    data = {
        "version": 1,
        "status": "draft",
        "sources": [{"id": "s1", "path": "sources/a.md"}],
        "deck": {"thesis": "", "tone": [], "data_density": 0, "quote_ratio": 0, "image_availability": "none"},
        "units": [
            {"id": "u01", "source": "s1", "lines": [1, 1], "excerpt": "a", "shape": "claim",
             "weight": "core", "emotion": "neutral", "numbers": [], "must_keep": []},
            {"id": "u01", "source": "s9", "lines": [3, 2], "excerpt": "b", "shape": "claim",
             "weight": "core", "emotion": "neutral", "numbers": [], "must_keep": []},
        ],
    }
    assert validate.detect_kind(data) == "content_map"
    result = validate.validate_data("content_map", data)
    assert not result.ok
    joined = " ".join(result.errors)
    assert "duplicated" in joined and "not declared" in joined and "end 2 < start 3" in joined


def _review(data: dict) -> dict:
    data["status"] = "reviewed"
    data["deck"]["thesis"] = "增长靠外卖，堂食在失血"
    data["deck"]["tone"] = ["analytical", "sober"]
    return data


def _outline(pages: list[tuple[str, str, list[str] | None]]) -> str:
    lines = ["# T", ""]
    for index, (role, title, units) in enumerate(pages, 1):
        lines += [f"## {index:02d} {title}｜breathing", "", f"- 角色：{role}"]
        if units is not None:
            lines.append(f"- 内容单元：{', '.join(units)}")
        lines.append("")
    return "\n".join(lines)


def test_final_gate_requires_review_and_outline_references(tmp_path):
    deck = _deck_from_case(tmp_path, "ops-review")
    data = _prepass(deck)

    draft = ca.check_content_map(deck, final=True)
    assert any("status must be 'reviewed'" in e for e in draft.errors)
    assert any("thesis is empty" in e for e in draft.errors)

    _save(deck, _review(data))
    keep_units = [u["id"] for u in data["units"] if u["must_keep"]]
    (deck / "outline.md").write_text(
        _outline([("cover", "封面", None), ("content", "证据", keep_units[:-1]), ("content", "行动", ["u99"])]),
        encoding="utf-8",
    )
    result = ca.check_content_map(deck, final=True)
    assert any("unknown unit u99" in e for e in result.errors)
    assert any(f"{keep_units[-1]} carries brief.must_keep" in e for e in result.errors)

    (deck / "outline.md").write_text(
        _outline([("cover", "封面", None), ("content", "证据", keep_units)]), encoding="utf-8"
    )
    result = ca.check_content_map(deck, final=True)
    assert result.ok, result.errors


def test_outline_without_unit_lines_warns_in_draft_and_fails_final(tmp_path):
    deck = _deck_from_case(tmp_path, "launch")
    _save(deck, _review(_prepass(deck)))
    (deck / "outline.md").write_text(_outline([("content", "A", None), ("content", "B", None)]), encoding="utf-8")
    assert any("no `- 内容单元：`" in w for w in ca.check_content_map(deck).warnings)
    assert any("no `- 内容单元：`" in e for e in ca.check_content_map(deck, final=True).errors)


def test_thesis_length_limit(tmp_path):
    deck = _deck_from_case(tmp_path, "launch")
    data = _review(_prepass(deck))
    data["deck"]["thesis"] = "这是一句非常非常长的主张" * 4
    _save(deck, data)
    assert any("CJK units" in e for e in ca.check_content_map(deck, final=True).errors)


def test_summary_lists_must_keep_mapping(tmp_path):
    deck = _deck_from_case(tmp_path, "meeting-notes")
    _prepass(deck)
    text = (deck / "content_map.md").read_text(encoding="utf-8")
    assert "## brief.must_keep 映射" in text
    assert "未找到对应单元" not in text
    assert "（待填写）" in text  # draft thesis/tone are visibly missing


def test_must_keep_number_missing_from_page_text_warns(tmp_path):
    """M12.5 regression: the unit was referenced but the fact's number never reached a page."""
    deck = _deck_from_case(tmp_path, "launch")
    data = _review(_prepass(deck))
    _save(deck, data)
    brief = json.loads((deck / "brief.json").read_text(encoding="utf-8"))
    brief["must_keep"] = ["日活 3.2 万，比前一周掉 9%", "总额 1,240 万元"]
    (deck / "brief.json").write_text(json.dumps(brief, ensure_ascii=False), encoding="utf-8")
    units = [u["id"] for u in data["units"]]
    base = _outline([("content", "日活掉了 9%", units)])
    (deck / "outline.md").write_text(base + "\n- 屏幕文字：1240 万元\n- 备注：日活 3.2 万\n", encoding="utf-8")
    warnings = [w for w in ca.check_content_map(deck).warnings if "do not appear" in w]
    assert len(warnings) == 1
    assert "3.2" in warnings[0] and "9" not in warnings[0].split("do not appear")[0].split("numbers")[1]
    (deck / "outline.md").write_text(base + "\n- 屏幕文字：3.2 万；1,240 万元\n", encoding="utf-8")
    assert not [w for w in ca.check_content_map(deck).warnings if "do not appear" in w]
