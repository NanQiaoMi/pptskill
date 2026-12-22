"""M13 PR G: visual carriers, repeated layouts and element spacing."""

from __future__ import annotations

import copy
import itertools
import json
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

import archetype_fit
import deck_lint
import engine
import page_visuals
import validate
import visual_review
from test_visual_review import BASE_STORYBOARD, _make_deck

ROOT = Path(__file__).resolve().parents[1]
EXEMPLARS = ROOT / "skill" / "deck-designer" / "references" / "exemplars"
CRAFT_CODES = {
    "VISUAL_CARRIER_MISSING",
    "TYPE_ONLY_RUN",
    "LAYOUT_REPEAT",
    "ELEMENT_CROWDING",
    "UNIT_DETACHED",
}


def _svg(body: str) -> ET.Element:
    return ET.fromstring(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" font-family="\'Inter\', sans-serif">'
        f'<rect data-pptx-role="background" width="1280" height="720" fill="#FFFFFF"/>{body}</svg>'
    )


def _craft(deck: Path, **kwargs) -> dict[str, list[deck_lint.LintFinding]]:
    out: dict[str, list[deck_lint.LintFinding]] = {}
    for finding in deck_lint.lint_deck(deck, craft=True, **kwargs).findings:
        if finding.code in CRAFT_CODES:
            out.setdefault(finding.code, []).append(finding)
    return out


# ---------------------------------------------------------------- calibration


def test_exemplars_trip_no_spacing_or_repeat_rule() -> None:
    config = deck_lint.DEFAULT_LINT_CONFIG
    files = sorted(EXEMPLARS.glob("*/*.svg"))
    assert len(files) == 48
    signatures: dict[str, list] = {}
    for path in files:
        root = ET.parse(path).getroot()
        assert not page_visuals.crowded_pairs(
            root,
            label_ratio=config["crowding_label_ratio"],
            display_ratio=config["crowding_display_ratio"],
            display_px=config["crowding_display_px"],
        ), path
        assert not page_visuals.detached_units(
            root, max_gap_ratio=config["unit_gap_ratio"], min_number_px=config["unit_number_min_px"]
        ), path
        signatures.setdefault(path.parent.name, []).append((path.stem, page_visuals.layout_signature(root)))
    for pages in signatures.values():
        for (name_a, a), (name_b, b) in itertools.combinations(pages, 2):
            assert page_visuals.layout_similarity(a, b) < config["layout_repeat_similarity"], (name_a, name_b)


@pytest.mark.parametrize("name", ["flowos-stage", "async-essay"])
def test_flagship_samples_plan_visuals_and_pass(name: str) -> None:
    deck = ROOT / "samples" / name
    board = json.loads((deck / "storyboard.json").read_text(encoding="utf-8"))
    assert all(slide.get("visual") for slide in board["slides"])
    assert deck_lint.lint_deck(deck).findings == []


def test_baseline_repeat_is_found() -> None:
    found = _craft(ROOT / "evals" / "baseline" / "ops-review")
    pairs = [f.details["slides"] for f in found["LAYOUT_REPEAT"]]
    assert ["04_delivery_margin", "07_costs"] in pairs


def test_m12_spacing_defects_are_found() -> None:
    found = _craft(ROOT / "evals" / "m12" / "ops-review")
    assert "LAYOUT_REPEAT" not in found
    crowded = {f.slide_id: f.details["pairs"] for f in found["ELEMENT_CROWDING"]}
    assert any(p["a"] == "单均价（元）" and p["b"] == "41.0" for p in crowded["04_delivery_margin"])
    assert {f.slide_id for f in found["UNIT_DETACHED"]} == {"02_revenue", "04_delivery_margin"}


# ---------------------------------------------------------------- gating


def test_rules_stay_off_without_visual_field() -> None:
    codes = {f.code for f in deck_lint.lint_deck(ROOT / "evals" / "m12" / "ops-review").findings}
    assert not codes & CRAFT_CODES


def test_missing_carrier_and_partial_scope(tmp_path: Path) -> None:
    deck = tmp_path / "deck"
    shutil.copytree(ROOT / "evals" / "baseline" / "ops-review", deck)
    path = deck / "storyboard.json"
    board = json.loads(path.read_text(encoding="utf-8"))
    board["slides"][3]["visual"] = {"carrier": "image", "job": "看见差距"}
    path.write_text(json.dumps(board, ensure_ascii=False), encoding="utf-8")
    report = deck_lint.lint_deck(deck)
    missing = [f for f in report.findings if f.code == "VISUAL_CARRIER_MISSING"]
    assert [f.slide_id for f in missing] == ["04_delivery_margin"]
    # A pair is reported whichever of its two slides is selected.
    for selected in ("04", "07"):
        partial = deck_lint.lint_deck(deck, slides=selected)
        assert any(f.code == "LAYOUT_REPEAT" and "07_costs" in f.details["slides"] for f in partial.findings)


# ---------------------------------------------------------------- detection


@pytest.mark.parametrize(
    "body, expected, absent",
    [
        ('<text x="64" y="100" font-size="24">只有一句话</text>', set(), {"chart", "image", "type-art"}),
        ('<text x="64" y="300" font-size="160">68%</text>', {"type-art"}, {"chart"}),
        ('<g data-pptx-role="decoration"><image x="800" y="100" width="400" height="400" href="a.png"/></g>', {"image"}, {"chart"}),
        ('<rect x="64" y="200" width="500" height="40"/><rect x="64" y="260" width="300" height="40"/>', {"chart"}, {"image"}),
        ('<rect x="64" y="200" width="1152" height="1"/><rect x="64" y="300" width="1152" height="1"/>', set(), {"chart", "diagram"}),
    ],
)
def test_detect_visuals(body: str, expected: set[str], absent: set[str]) -> None:
    found = page_visuals.detect_visuals(_svg(body))
    assert expected <= found and not absent & found


def test_path_points_handles_relative_commands() -> None:
    assert page_visuals.path_points("M10 10 l20 0 v30 h-20 z") == [(10, 10), (30, 10), (30, 40), (10, 40)]
    assert page_visuals.path_points("M0 0 A5 5 0 0 1 10 10")[-1] == (10, 10)


def test_unit_in_tspan_is_attached_and_far_unit_is_not() -> None:
    near = _svg('<g><text x="64" y="300" font-size="200">1.86<tspan font-size="44">亿元</tspan></text></g>')
    far = _svg('<g><text x="64" y="300" font-size="200">1.86</text><text x="560" y="300" font-size="44">亿元</text></g>')
    kwargs = {"max_gap_ratio": 1.0, "min_number_px": 40.0}
    assert page_visuals.detached_units(near, **kwargs) == []
    assert page_visuals.detached_units(far, **kwargs)[0]["unit"] == "亿元"


# ---------------------------------------------------------------- suggestions, brief, review


def test_suggest_carriers_needs_numbers_for_charts_and_respects_style() -> None:
    numbers = [{"raw": "3%", "value": "3"}]
    trend = {"id": "u01", "shape": "trend", "weight": "core", "numbers": numbers}
    assert page_visuals.suggest_carriers([trend])[0][0] == "chart"
    assert page_visuals.suggest_carriers([{**trend, "numbers": []}])[0][0] == "type-art"
    parallel = {"id": "u02", "shape": "parallel", "weight": "core"}
    assert page_visuals.suggest_carriers([parallel])[0][0] == "icon-set"
    swiss = json.loads(
        (ROOT / "skill/deck-designer/references/style-presets/swiss-data.json").read_text(encoding="utf-8")
    )
    assert page_visuals.suggest_carriers([parallel], swiss)[0][0] == "table"
    assert set(page_visuals.SHAPE_CARRIERS) == set(archetype_fit.PRIMARY)


def test_suggest_archetypes_lists_carriers() -> None:
    pages = archetype_fit.suggest(ROOT / "samples" / "async-essay")
    assert all(page.carriers for page in pages)
    assert "画面载体" in archetype_fit.render_markdown(pages)


def test_validate_visual_field() -> None:
    board = json.loads((ROOT / "samples/async-essay/storyboard.json").read_text(encoding="utf-8"))
    assert validate.validate_data("storyboard", board).warnings == []
    board["slides"][1]["visual"]["source_units"] = ["u99"]
    del board["slides"][2]["visual"]
    warnings = "\n".join(validate.validate_data("storyboard", board).warnings)
    assert "u99" in warnings and "has no `visual`" in warnings
    board["slides"][1]["visual"]["carrier"] = "sticker"
    assert not validate.validate_data("storyboard", board).ok


def test_brief_and_packet_show_the_planned_visual(tmp_path: Path) -> None:
    visual = {"carrier": "chart", "job": "三分之二的会可以取消", "source_units": ["u02"]}
    assert any("三分之二的会可以取消" in line for line in engine._copy_spec_lines({"visual": visual}))
    board = copy.deepcopy(BASE_STORYBOARD)
    board["slides"][1]["visual"] = visual
    packet = visual_review.build_review_packet(_make_deck(tmp_path, storyboard=board))
    assert packet.ok and "三分之二的会可以取消" in packet.packet_md.read_text(encoding="utf-8")


def test_repeat_and_text_runs_cap_every_slide_involved(tmp_path: Path) -> None:
    deck = tmp_path / "deck"
    shutil.copytree(ROOT / "evals" / "baseline" / "ops-review", deck)
    path = deck / "storyboard.json"
    board = json.loads(path.read_text(encoding="utf-8"))
    board["slides"][2]["visual"] = {"carrier": "chart", "job": "渠道占比"}
    path.write_text(json.dumps(board, ensure_ascii=False), encoding="utf-8")
    caps, note = visual_review._lint_score_caps(deck)
    assert note is None
    for slide_id in ("04_delivery_margin", "07_costs"):
        assert ("style_consistency", 3, "LAYOUT_REPEAT") in caps[slide_id]
    for slide_id in ("07_costs", "08_q4_actions", "09_decision"):
        assert ("image_integration", 3, "TYPE_ONLY_RUN") in caps[slide_id]
