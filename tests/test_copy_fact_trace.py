"""M12 PR D: copy plan (hero / emphasis), semantic line breaks and fact tracing."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import content_analyze
import deck_lint
import engine
import validate
import visual_review

ROOT = Path(__file__).resolve().parents[1]

STYLE = {
    "preset": "swiss-minimal",
    "engine": {"visual_style": "swiss-minimal", "mode": "pyramid"},
    "palette": {"bg": "#FAFAF7", "text": "#111111", "muted": "#575753", "accent": "#E4572E"},
    "type": {"latin": "Segoe UI", "cjk": "Microsoft YaHei", "scale": 1.333, "body_px": 24},
    "shape_language": "直角、细线、无阴影",
    "image_direction": "高对比黑白摄影",
    "motion_language": "apple",
    "reference_images": [],
}

SOURCE = "# 季度复盘\n\n本季度营收 1.86 亿元，同比增长 14.2%。外卖毛利率下降 7 个百分点。\n"


def _slide(slide_id: str = "02_data", **extra) -> dict:
    slide = {
        "id": slide_id,
        "role": "content",
        "archetype": "big-kpi",
        "message": "营收增长但利润承压",
        "content": {"headline": "营收增长"},
        "hierarchy": ["headline", "hero"],
        "density": "anchor",
        "images": [],
        "motion": {"units": [{"id": "headline", "role": "hero"}], "transition": "default"},
        "notes": "讲稿。",
    }
    slide.update(extra)
    return slide


def _svg(*texts: tuple[str, int, str]) -> str:
    body = "\n".join(
        f'<text x="80" y="{120 + i * 110}" font-size="{size}" fill="{fill}">{text}</text>'
        for i, (text, size, fill) in enumerate(texts)
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" '
        'data-pptx-page-role="content">\n'
        '<rect id="bg" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>\n'
        f"{body}\n</svg>\n"
    )


def _deck(tmp_path: Path, svg: str, slide: dict, *, content_map: bool = False) -> Path:
    deck = tmp_path / "deck"
    (deck / "svg_output").mkdir(parents=True)
    (deck / "style.json").write_text(json.dumps(STYLE, ensure_ascii=False), encoding="utf-8")
    board = {
        "deck": "copy-test",
        "canvas": "ppt169",
        "language": "zh-CN",
        "motion_language": "apple",
        "slides": [slide],
    }
    (deck / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), encoding="utf-8")
    (deck / "svg_output" / f"{slide['id']}.svg").write_text(svg, encoding="utf-8")
    if content_map:
        (deck / "sources").mkdir()
        (deck / "sources" / "input.md").write_text(SOURCE, encoding="utf-8")
        cmap = content_analyze.build_content_map(deck, {})
        (deck / "content_map.json").write_text(json.dumps(cmap, ensure_ascii=False), encoding="utf-8")
    return deck


def _codes(deck: Path, code: str) -> list[deck_lint.LintFinding]:
    report = deck_lint.lint_deck(deck, include_deck_rules=False)
    return [f for f in report.findings if f.code == code]


# ---------------------------------------------------------------- schema / validate


def test_storyboard_schema_accepts_copy_and_derived() -> None:
    result = validate.validate_data(
        "storyboard",
        {
            "deck": "d",
            "canvas": "ppt169",
            "language": "zh-CN",
            "motion_language": "apple",
            "slides": [
                _slide(
                    content_units=["u01", "u03"],
                    copy={"headline": "营收增长", "hero": "1.86 亿元", "emphasis": ["14.2%"]},
                    derived=[{"value": "16", "expr": "6 + 10", "from": ["u01"]}],
                )
            ],
        },
    )
    assert result.errors == []


def test_storyboard_schema_rejects_three_emphasis_spans() -> None:
    result = validate.validate_data(
        "storyboard",
        {
            "deck": "d",
            "canvas": "ppt169",
            "language": "zh-CN",
            "motion_language": "apple",
            "slides": [_slide(copy={"headline": "h", "hero": "x", "emphasis": ["a", "b", "c"]})],
        },
    )
    assert result.errors


@pytest.mark.parametrize(
    "expr, value, ok",
    [("6 + 10", "16", True), ("11.4 / 8", "1.4", True), ("2 * 3", "7", False), ("__import__('os')", "1", False)],
)
def test_derived_expression_check(expr: str, value: str, ok: bool) -> None:
    assert (validate.check_derived_expression(expr, value) is None) is ok


def test_validate_flags_wrong_derived_value_and_long_headline(tmp_path: Path) -> None:
    board = {
        "deck": "d",
        "canvas": "ppt169",
        "language": "zh-CN",
        "motion_language": "apple",
        "slides": [
            _slide(
                copy={"headline": "这是一条明显超过一行长度限制的标题它会被要求拆分或删减到一行以内才好", "hero": "x"},
                derived=[{"value": "17", "expr": "6 + 10"}],
            )
        ],
    }
    path = tmp_path / "storyboard.json"
    path.write_text(json.dumps(board, ensure_ascii=False), encoding="utf-8")
    result = validate.validate_file(path, "storyboard")
    assert any("derived[0]" in e and "does not round" in e for e in result.errors)
    assert any("copy.headline" in w for w in result.warnings)


# ---------------------------------------------------------------- linebreak


def test_linebreak_prefers_punctuation_and_keeps_numbers_whole() -> None:
    best = content_analyze.suggest_linebreaks("Q3 营收 1.86 亿元，同比 +14.2%，建议 Q4 暂停新开直营门店", 16)[0]
    assert best["lines"][0].endswith("，")
    joined = "|".join(best["lines"])
    assert "1.86 亿元" in joined and "+14.2%" in joined


def test_linebreak_never_starts_line_with_closing_punctuation() -> None:
    for option in content_analyze.suggest_linebreaks("好工具的价值，不在于让你一直不停，而在于让你停下来", 12, top=5):
        for line in option["lines"][1:]:
            assert line[0] not in "，。、；：？！）」》"


def test_linebreak_avoids_orphan_last_line() -> None:
    for option in content_analyze.suggest_linebreaks("外卖卖得更多，每单赚得更少了", 12, top=5):
        assert content_analyze.cjk_units(option["lines"][-1]) >= 4


def test_linebreak_short_text_stays_single_line() -> None:
    assert content_analyze.suggest_linebreaks("增长靠外卖", 10) == [{"lines": ["增长靠外卖"], "score": 0.0}]


# ---------------------------------------------------------------- hero / emphasis lint


def test_hero_not_dominant_when_parallel_column_same_size(tmp_path: Path) -> None:
    svg = _svg(("营收增长", 40, "#111111"), ("1.86 亿元", 64, "#E4572E"), ("14.2%", 64, "#111111"))
    deck = _deck(tmp_path, svg, _slide(copy={"headline": "营收增长", "hero": "1.86 亿元"}))
    findings = _codes(deck, "HERO_NOT_DOMINANT")
    assert len(findings) == 1 and findings[0].details["rival_px"] == 64


def test_hero_dominant_passes(tmp_path: Path) -> None:
    svg = _svg(("营收增长", 40, "#111111"), ("1.86 亿元", 120, "#E4572E"), ("同比 +14.2%", 32, "#111111"))
    deck = _deck(tmp_path, svg, _slide(copy={"headline": "营收增长", "hero": "1.86 亿元"}))
    assert _codes(deck, "HERO_NOT_DOMINANT") == []
    assert _codes(deck, "HERO_MISSING") == []


def test_hero_spanning_tspans_is_one_block(tmp_path: Path) -> None:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" data-pptx-page-role="content">'
        '<rect id="bg" x="0" y="0" width="1280" height="720" fill="#FAFAF7"/>'
        '<text x="80" y="200" font-size="72" fill="#111111"><tspan x="80" y="200">增长靠外卖</tspan>'
        '<tspan x="80" y="290">堂食在失血</tspan></text>'
        '<text x="80" y="420" font-size="28" fill="#575753">Q3 复盘</text></svg>'
    )
    deck = _deck(tmp_path, svg, _slide(copy={"headline": "增长靠外卖", "hero": "增长靠外卖"}))
    assert _codes(deck, "HERO_NOT_DOMINANT") == []


def test_headline_split_into_two_texts_is_one_hero(tmp_path: Path) -> None:
    """Two lines drawn as two <text> elements: neither is the other's rival, and the phrase is there."""
    lines = (("好工具会让你", 80, "#E4572E"), ("停下来", 80, "#E4572E"), ("一句说明", 24, "#111111"))
    for hero in ("好工具会让你停下来", "会让你停下来"):
        deck = _deck(tmp_path / hero, _svg(*lines), _slide(copy={"headline": "好工具", "hero": hero}))
        codes = {f.code for f in deck_lint.lint_deck(deck, include_deck_rules=False).findings}
        assert not codes & {"HERO_NOT_DOMINANT", "HERO_MISSING", "EMPHASIS_OVERUSE"}


def test_far_apart_texts_never_join_into_a_hero(tmp_path: Path) -> None:
    def page(second: str) -> str:
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" data-pptx-page-role="content">'
            '<text x="80" y="140" font-size="48" fill="#111111">好工具会让你</text>'
            f'<text {second} font-size="48" fill="#111111">停下来</text></svg>'
        )

    plan = _slide(copy={"headline": "好工具", "hero": "好工具会让你停下来"})
    for name, second, missing in (("near", 'x="80" y="204"', 0), ("below", 'x="80" y="640"', 1), ("beside", 'x="1000" y="140"', 1)):
        assert len(_codes(_deck(tmp_path / name, page(second), plan), "HERO_MISSING")) == missing, name


def test_neighbouring_numbers_never_join_into_a_hero(tmp_path: Path) -> None:
    deck = _deck(tmp_path, _svg(("1", 80, "#111111"), ("86 亿元", 80, "#111111")), _slide(copy={"headline": "营收", "hero": "186 亿元"}))
    assert len(_codes(deck, "HERO_MISSING")) == 1


def test_hero_missing(tmp_path: Path) -> None:
    svg = _svg(("营收增长", 40, "#111111"), ("1.9 亿", 96, "#E4572E"))
    deck = _deck(tmp_path, svg, _slide(copy={"headline": "营收增长", "hero": "1.86 亿元"}))
    assert len(_codes(deck, "HERO_MISSING")) == 1


def test_emphasis_overuse(tmp_path: Path) -> None:
    svg = _svg(
        ("三件事", 96, "#E4572E"),
        ("减亏 600 万", 28, "#E4572E"),
        ("复购回到 33%", 28, "#E4572E"),
        ("佣金降到 15%", 28, "#E4572E"),
    )
    deck = _deck(tmp_path, svg, _slide(copy={"headline": "三件事", "hero": "三件事"}))
    findings = _codes(deck, "EMPHASIS_OVERUSE")
    assert len(findings) == 1 and len(findings[0].details["runs"]) == 3


def test_copy_rules_inactive_without_copy(tmp_path: Path) -> None:
    svg = _svg(("营收增长", 64, "#E4572E"), ("a", 64, "#E4572E"), ("b", 64, "#E4572E"), ("c", 64, "#E4572E"))
    deck = _deck(tmp_path, svg, _slide())
    report = deck_lint.lint_deck(deck, include_deck_rules=False)
    assert not {f.code for f in report.findings} & {"HERO_NOT_DOMINANT", "HERO_MISSING", "EMPHASIS_OVERUSE"}


# ---------------------------------------------------------------- fact trace


def test_fact_trace_flags_invented_number(tmp_path: Path) -> None:
    svg = _svg(("营收 1.86 亿元", 64, "#111111"), ("覆盖 415 家门店", 28, "#111111"))
    deck = _deck(tmp_path, svg, _slide(), content_map=True)
    findings = _codes(deck, "FACT_TRACE")
    assert len(findings) == 1 and findings[0].details["numbers"] == ["415 家"]


def test_fact_trace_accepts_source_and_derived_numbers(tmp_path: Path) -> None:
    svg = _svg(("营收 1.86 亿元", 64, "#111111"), ("同比 14.2%，合计 16 周", 28, "#111111"))
    deck = _deck(
        tmp_path, svg, _slide(derived=[{"value": "16", "expr": "6 + 10"}]), content_map=True
    )
    assert _codes(deck, "FACT_TRACE") == []


def test_fact_trace_inactive_without_content_map(tmp_path: Path) -> None:
    svg = _svg(("覆盖 415 家门店", 64, "#111111"))
    deck = _deck(tmp_path, svg, _slide())
    assert _codes(deck, "FACT_TRACE") == []


def test_fact_trace_ignores_page_number_chrome(tmp_path: Path) -> None:
    svg = _svg(("营收 1.86 亿元", 64, "#111111")).replace(
        "</svg>",
        '<g id="chrome" data-pptx-role="chrome"><text x="1180" y="690" font-size="14" '
        'fill="#575753">02 / 09</text></g></svg>',
    )
    deck = _deck(tmp_path, svg, _slide(), content_map=True)
    assert _codes(deck, "FACT_TRACE") == []


# ---------------------------------------------------------------- review caps + brief


def test_review_caps_and_fact_blocker(tmp_path: Path) -> None:
    svg = _svg(("覆盖 415 家门店", 64, "#111111"), ("1.86 亿元", 64, "#E4572E"))
    deck = _deck(tmp_path, svg, _slide(copy={"headline": "h", "hero": "1.86 亿元"}), content_map=True)
    caps, warning = visual_review._lint_score_caps(deck)
    assert warning is None
    codes = {code for _, _, code in caps["02_data"]}
    assert {"HERO_NOT_DOMINANT", "FACT_TRACE"} <= codes
    assert ("focal_hierarchy", 3, "HERO_NOT_DOMINANT") in caps["02_data"]


def test_authoring_brief_lists_copy_plan() -> None:
    lines = engine._copy_spec_lines(
        _slide(
            content_units=["u02"],
            copy={"headline": "营收增长", "hero": "1.86 亿元", "emphasis": ["14.2%"]},
            derived=[{"value": "16", "expr": "6 + 10"}],
        )
    )
    text = "\n".join(lines)
    assert "`1.86 亿元`" in text and "`14.2%`" in text and "`u02`" in text and "`6 + 10`" in text


def test_flagship_samples_stay_clean() -> None:
    for name in ("flowos-stage", "async-essay"):
        report = deck_lint.lint_deck(ROOT / "samples" / name)
        assert report.findings == [], (name, [f.code for f in report.findings])
