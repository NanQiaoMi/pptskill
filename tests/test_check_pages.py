"""M14 PR W: rules from the cold start check: hollow columns, repeated charts, checking while drawing."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

import deck_lint
import engine
import iso_kit
import motion_plan
import page_visuals
import visual_review

HEAD = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">'


def _page(body: str) -> ET.Element:
    return ET.fromstring(f"{HEAD}{body}</svg>")


def _text(x: float, y: float, words: str, size: int = 32) -> str:
    return f'<text x="{x}" y="{y}" font-size="{size}">{words}</text>'


def _bars(widths: tuple[int, ...], top: int = 240) -> str:
    return "".join(f'<rect x="200" y="{top + 80 * i}" width="{w}" height="36" fill="#333333"/>' for i, w in enumerate(widths))


def _craft(pages: list[tuple[dict, ET.Element]]) -> list[deck_lint.LintFinding]:
    findings: list[deck_lint.LintFinding] = []
    deck_lint._check_visual_craft(pages, deck_lint._resolve_lint_config(None), findings)
    return findings


def _hollow(slide: dict, body: str) -> list[dict]:
    return [f.details for f in _craft([(slide, _page(body))]) if f.details.get("kind") == "column_empty"]


LEFT_STOPS = _text(64, 120, "左栏只有一个标题而已", 40) + '<rect x="700" y="100" width="480" height="440" fill="#333333"/>'


def test_a_column_that_stops_halfway_is_reported_with_its_place() -> None:
    (found,) = _hollow({"id": "05", "role": "content", "archetype": "three-pillar"}, LEFT_STOPS)
    assert found["column_px"][0] == 64 and found["empty_ratio"] > 0.7


@pytest.mark.parametrize(
    ("slide", "body"),
    [
        ({"id": "01", "role": "cover", "archetype": "cover-hero"}, LEFT_STOPS),
        ({"id": "02", "role": "content", "archetype": "statement"}, LEFT_STOPS),
        # both columns reach the lower part of the page
        ({"id": "03", "role": "content"}, LEFT_STOPS + _text(64, 520, "左栏下方还有一句说明文字")),
        # a narrow item of a row is not a column of the page
        ({"id": "04", "role": "content"}, _text(64, 120, "窄条") + '<rect x="700" y="100" width="480" height="440" fill="#333333"/>'),
        # a large drawing below spans the page
        ({"id": "06", "role": "content"}, LEFT_STOPS + '<path d="M64 300H1216V620H64Z" fill="#CC3333"/>'),
    ],
)
def test_pages_that_are_empty_on_purpose_or_full_are_left_alone(slide: dict, body: str) -> None:
    assert _hollow(slide, body) == []


def test_chart_forms_tell_ranked_bars_from_equal_or_scattered_marks() -> None:
    assert page_visuals.chart_forms(_page(_bars((500, 300, 120)))) == {"bar"}
    assert page_visuals.chart_forms(_page(_bars((300, 300, 300)))) == set()
    columns = "".join(f'<rect x="{200 + 90 * i}" y="{600 - h}" width="60" height="{h}" fill="#333333"/>' for i, h in enumerate((300, 150)))
    assert page_visuals.chart_forms(_page(columns)) == {"column"}
    slanted = "".join(f'<path d="M100 {y}L{100 + w} {y + 70}L{100 + w} {y + 100}L100 {y + 30}Z" fill="#333333"/>' for y, w in ((100, 400), (300, 200)))
    assert page_visuals.chart_forms(_page(slanted)) == set()  # the sides of a box seen at an angle
    lying = "".join(f'<path d="M100 {y}L{100 + w} {y}L{100 + w} {y + 40}L100 {y + 40}Z" fill="#333333"/>' for y, w in ((100, 400), (300, 200)))
    assert page_visuals.chart_forms(_page(lying)) == {"bar"}


@pytest.mark.parametrize(
    ("deck", "reported"),
    [
        ("BBB", ["1", "2", "3"]),  # three in a row
        ("BB-B", None),
        ("BB-B-B", ["1", "2", "4", "6"]),  # too many in the deck
        ("B-B-B", None),
    ],
)
def test_the_same_chart_again_and_again(deck: str, reported: list[str] | None) -> None:
    pages = [
        ({"id": str(i), "role": "content"}, _page(_bars((500, 300)) if kind == "B" else _text(64, 300, "大字", 96)))
        for i, kind in enumerate(deck, 1)
    ]
    found = [f for f in _craft(pages) if f.code == "CHART_FORM_REPEAT"]
    assert [f.details["slides"] for f in found] == ([reported] if reported else [])
    assert "CHART_FORM_REPEAT" in deck_lint.MULTI_SLIDE_CODES and "CHART_FORM_REPEAT" in visual_review.LINT_SCORE_CAPS


# ---------------------------------------------------------------- check while drawing


@pytest.fixture
def deck(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "svg_output").mkdir()
    slides = [{"id": f"{n:02d}", "role": "content"} for n in range(1, 7)]
    (tmp_path / "storyboard.json").write_text(json.dumps({"slides": slides}), encoding="utf-8")
    monkeypatch.setattr(engine, "verify_alignment", lambda deck: engine.AlignmentResult(ok=True))
    monkeypatch.setattr(deck_lint, "lint_deck", lambda *a, **k: deck_lint._build_report([]))
    _gate(monkeypatch, True)
    return tmp_path


def _gate(monkeypatch: pytest.MonkeyPatch, ok: bool) -> list[str]:
    stages: list[str] = []

    def fake(deck, *, stage):
        stages.append(stage)
        return {"ok": ok, "stdout": "" if ok else "  [ERROR] text leaves its box\n  [ERROR] With errors: 1", "stderr": "", "report": "r"}

    monkeypatch.setattr(engine, "quality_check", fake)
    return stages


def _draw(deck: Path, *pages: str, words: str = "x") -> None:
    for page in pages:
        (deck / "svg_output" / f"{page}.svg").write_text(f"{HEAD}{words}</svg>", encoding="utf-8")


def test_pages_are_remembered_until_they_change(deck: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stages = _gate(monkeypatch, True)
    _draw(deck, "01", "02")
    assert engine.unchecked_pages(deck) == ["01", "02"]
    result = engine.check_pages(deck)
    assert result["ok"] and result["missing"] == ["03", "04", "05", "06"] and not result["too_many_new_pages"]
    assert engine.unchecked_pages(deck) == []

    _draw(deck, "02", words="changed")
    _draw(deck, "03", "04", "05", "06")
    assert engine.unchecked_pages(deck) == ["02", "03", "04", "05", "06"]
    assert engine.unchecked_pages(deck, ["01"]) == []
    engine.check_pages(deck)
    assert engine.unchecked_pages(deck) == [] and stages == ["early", "final"]


def test_a_failed_check_clears_nothing_and_says_why(deck: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _gate(monkeypatch, False)
    _draw(deck, "01", "02", "03", "04", "05")
    result = engine.check_pages(deck)
    assert not result["ok"] and result["errors"] == ["quality-check: [ERROR] text leaves its box"]
    assert result["too_many_new_pages"] and len(engine.unchecked_pages(deck)) == 5
    # the next try is about the same pages, not about new ones
    assert engine.check_pages(deck)["new_pages"] == []


def test_the_review_does_not_start_on_unchecked_pages(deck: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _draw(deck, "01")
    assert visual_review.main(["packet", str(deck)]) == 1
    assert "check-pages" in capsys.readouterr().err
    visual_review.main(["packet", str(deck), "--no-page-check"])
    assert "check-pages" not in capsys.readouterr().err
    engine.check_pages(deck)
    visual_review.main(["packet", str(deck)])
    assert "check-pages" not in capsys.readouterr().err


# ---------------------------------------------------------------- smaller repairs


def test_blocks_of_one_colour_that_hide_each_other_stay_apart() -> None:
    stack = iso_kit.picture({"back": (0, 0, 0, 10, 10, 10), "front": (4, 4, 4, 10, 10, 10)}, ("top", "side", "side"))
    for _style, faces in iso_kit.merge(stack):
        assert not any(iso_kit._cover(a, b) for n, a in enumerate(faces) for b in faces[n + 1:])


@pytest.mark.parametrize(
    ("before", "after", "transition"),
    [
        ({"role": "cover", "copy": {"headline": "Q3 经营复盘"}}, {"copy": {"headline": "Q4 只做三件事"}}, "default"),
        ({"role": "content", "copy": {"headline": "Q2 收入"}}, {"message": "Q3 没完成，Q4 停开新店"}, "default"),
        ({"role": "content", "copy": {"headline": "Q3 收入"}}, {"copy": {"headline": "Q4 收入"}}, "advance"),
    ],
)
def test_naming_two_quarters_is_not_a_step_forward(tmp_path: Path, before: dict, after: dict, transition: str) -> None:
    assert motion_plan._relation(tmp_path, {"id": "01", **before}, {"id": "02", **after}).transition == transition
