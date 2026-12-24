"""Tests for the M12 evaluation harness (evals/run_eval.py)."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
EVALS_DIR = REPO_ROOT / "evals"
if str(EVALS_DIR) not in sys.path:
    sys.path.insert(0, str(EVALS_DIR))

import run_eval  # noqa: E402
import validate  # noqa: E402

EXPECTED_CASES = {"ops-review", "essay", "training", "launch", "case-study", "meeting-notes"}


def test_all_six_cases_present_with_valid_brief():
    assert set(run_eval.list_cases()) == EXPECTED_CASES
    for case_id in EXPECTED_CASES:
        case = run_eval.load_case(case_id)
        assert case["id"] == case_id
        assert "虚构评测材料" in case["input_text"], "eval inputs must be marked fictional"
        result = validate.validate_data("brief", case["brief"])
        assert result.ok, (case_id, result.errors)


def test_must_keep_numbers_exist_in_their_inputs():
    """must_keep is ground truth: its numbers have to come from the input text."""
    for case_id in EXPECTED_CASES:
        case = run_eval.load_case(case_id)
        source = set(run_eval.extract_numbers(case["input_text"]))
        for item in case["brief"]["must_keep"]:
            for number in run_eval.extract_numbers(item, significant_only=True):
                assert number in source, (case_id, item, number)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("营收 1.86 亿元，同比 +14.2%", ["1.86", "14.2"]),
        ("约 1,200 次切换", ["1200"]),
        ("1.50 倍", ["1.5"]),
        ("02 / 08 页脚", []),
        ("第 3 步，P99 延迟 +20%", ["20"]),
        ("01 统一上下文", []),
        ("12 人试点", ["12"]),
    ],
)
def test_extract_numbers_significant(text, expected):
    assert run_eval.extract_numbers(text, significant_only=True) == expected


def test_number_trace_flags_numbers_missing_from_source():
    result = run_eval.number_trace(
        {"s1": "11.4 小时，约 1.4 天", "s2": "按 8 小时折算 37%"},
        "每周 11.4 小时，37% 返工",
    )
    assert result["total"] == 3
    assert result["untraced"] == [{"slide": "s1", "number": "1.4"}]
    assert result["rate"] == pytest.approx(0.667, abs=1e-3)


def test_must_keep_coverage_requires_numbers_and_text():
    items = ["30 天复购率从 34% 降到 29%", "需董事会决策：暂停新开直营门店"]
    deck_text = "30 天复购率 34% 降到 29%"
    cov = run_eval.must_keep_coverage(items, deck_text)
    assert cov["items"][0]["covered"] is True
    assert cov["items"][1]["covered"] is False
    assert cov["rate"] == 0.5


def test_archetype_fit_flags():
    assert run_eval.archetype_fit_flags(
        {"archetype": "big-kpi", "content": {"metric": "效率提升", "label": "显著"}}
    )
    assert not run_eval.archetype_fit_flags(
        {"archetype": "big-kpi", "content": {"metric": "11.4", "unit": "小时"}}
    )
    assert run_eval.archetype_fit_flags(
        {"archetype": "three-pillar", "content": {"pillars": ["a", "b", "c", "d"]}}
    )
    assert not run_eval.archetype_fit_flags(
        {"archetype": "three-pillar", "content": {"pillars": ["a", "b", "c"]}}
    )
    assert run_eval.archetype_fit_flags({"archetype": "timeline", "content": {"steps": ["a", "b"]}})


def test_parse_outline_pages_and_headline_units():
    pages = run_eval.parse_outline_pages("# T\n\n## 01 封面｜anchor\n\n## 02 收入增长 32%｜dense\n")
    assert pages == [
        {"index": "01", "title": "封面", "density": "anchor"},
        {"index": "02", "title": "收入增长 32%", "density": "dense"},
    ]
    assert run_eval.cjk_units("收入增长 32%") == 5.5


def test_score_freeze_report_compare_on_flagship_sample(tmp_path, capsys):
    """End-to-end on the committed flowos-stage sample, scored against its own input."""
    sample = REPO_ROOT / "samples" / "flowos-stage"
    deck = tmp_path / "eval-flowos"
    shutil.copytree(sample, deck)
    cases = tmp_path / "cases" / "flowos"
    cases.mkdir(parents=True)
    brief = json.loads((sample / "brief.json").read_text(encoding="utf-8"))
    (cases / "case.json").write_text(
        json.dumps({"id": "flowos", "label": "x", "brief": brief}, ensure_ascii=False),
        encoding="utf-8",
    )
    shutil.copy2(sample / "input-doc.md", cases / "input.md")
    case = run_eval.load_case("flowos", cases_dir=tmp_path / "cases")

    metrics = run_eval.score_deck(deck, case)
    assert metrics["structure"]["slide_count"] == 8
    assert metrics["structure"]["storyboard_errors"] == 0
    assert metrics["content"]["screen_source"] == "svg"
    assert metrics["lint"] == {"errors": 0, "warnings": 0, "by_code": {}}
    assert metrics["content"]["must_keep"]["rate"] >= 0.8
    assert 0 < metrics["content"]["number_trace"]["rate"] <= 1

    out = tmp_path / "results"
    (out / "flowos").mkdir(parents=True)
    (out / "flowos" / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False), encoding="utf-8")
    assert run_eval.main(["report", str(out)]) == 0
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["aggregate"]["cases"] == 1
    assert "flowos" in (out / "report.md").read_text(encoding="utf-8")

    other = tmp_path / "results2" / "flowos"
    other.mkdir(parents=True)
    changed = json.loads(json.dumps(metrics))
    changed["content"]["archetype_fit_flags"] = [{"slide": "x", "flag": "y"}]
    (other / "metrics.json").write_text(json.dumps(changed, ensure_ascii=False), encoding="utf-8")
    capsys.readouterr()
    assert run_eval.main(["compare", str(out), str(tmp_path / "results2")]) == 0
    assert "fit_flags" in capsys.readouterr().out


def _blind_case(root: Path, case_id: str, text: str, sheet: bytes | None = None) -> None:
    folder = root / case_id
    folder.mkdir(parents=True)
    (folder / "storyboard.json").write_text(
        json.dumps({"slides": [{"message": "m", "content": {"headline": text}}]}, ensure_ascii=False),
        encoding="utf-8",
    )
    if sheet:
        (folder / "contact_sheet.png").write_bytes(sheet)


def test_blind_page_hides_the_answer_and_writes_a_matching_key(tmp_path, capsys):
    base, cand = tmp_path / "run_old", tmp_path / "run_new"
    for index in range(6):
        _blind_case(base, f"c{index}", f"旧<{index}>")
        _blind_case(cand, f"c{index}", f"新<{index}>")
    _blind_case(base, "pic", "旧图", b"old-png")
    _blind_case(cand, "pic", "新图", b"new-png")
    _blind_case(base, "only-old", "x")

    out = tmp_path / "blind"
    assert run_eval.main(["blind", str(base), str(cand), "--out", str(out), "--seed", "3"]) == 0
    page = (out / "blind.html").read_text(encoding="utf-8")
    key = json.loads((out / "blind_key.json").read_text(encoding="utf-8"))
    assert set(key) == {"pic", *(f"c{i}" for i in range(6))}
    assert {k["A"] for k in key.values()} == {"baseline", "candidate"}
    printed = capsys.readouterr().out
    for leak in ("baseline", "candidate", "run_old", "run_new"):
        assert leak not in page and leak not in printed
    assert "旧&lt;0&gt;" in page and page.count("data:image/png;base64,") == 2
    for index in range(6):
        first = "旧" if key[f"c{index}"]["A"] == "baseline" else "新"
        other = "新" if first == "旧" else "旧"
        assert page.index(f"{first}&lt;{index}&gt;") < page.index(f"{other}&lt;{index}&gt;")


def test_numbers_right_after_chinese_are_read_whole() -> None:
    # A line break inside a sentence glues the text: 「合计亏损」+「1,240 万元」
    assert run_eval.extract_numbers("合计亏损1,240 万元，增长14.2%") == ["1240", "14.2"]
    assert run_eval.extract_numbers("2026 Q3") == ["2026"]
