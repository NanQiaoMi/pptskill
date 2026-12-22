"""PR S: transitions from page relations, charts that build up, asset motion, and reading an export back."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "skill" / "deck-designer" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import chart_kit  # noqa: E402
import deck_lint  # noqa: E402
import engine  # noqa: E402
import motion_compile  # noqa: E402
import motion_plan  # noqa: E402
import preview_motion  # noqa: E402

STYLE = json.loads((chart_kit.PRESET_DIR / "swiss-data.json").read_text("utf-8"))
MOTION_DIR = ROOT / "skill/deck-designer/references/motion"
BRIEF = json.loads((ROOT / "samples/flowos-stage/brief.json").read_text("utf-8")) | {"imagery": "auto"}


def _slide(slide_id: str, message: str, units: dict[str, str] | None = None, **extra) -> dict:
    units = units or {"headline": "hero"}
    motion = {"transition": "default", "units": [{"id": i, "role": r} for i, r in units.items()]} | extra.pop("motion", {})
    return {
        "id": slide_id, "role": "content", "archetype": "statement", "message": message, "content": {"headline": message},
        "hierarchy": list(units), "density": "breathing", "images": [], "motion": motion,
    } | extra


def _board(*slides: dict, language: str = "material") -> dict:
    return {"deck": "动效", "canvas": "ppt169", "language": "zh-CN", "motion_language": language, "slides": list(slides)}


def _text(unit: str, box: str, x: int, y: int, size: int, value: str) -> str:
    return (
        f'<g id="{unit}" data-pptx-bounds="{box}"><text x="{x}" y="{y}" font-family="Arial, Microsoft YaHei" '
        f'font-size="{size}" fill="#111111">{value}</text></g>'
    )


def _page(*groups: str, role: str = "content") -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720" lang="zh-CN" '
        f'data-pptx-page-role="{role}">\n  <rect id="bg" data-pptx-role="background" width="1280" height="720" fill="#FFFFFF"/>\n  '
        + "\n  ".join(groups) + "\n</svg>\n"
    )


def _deck(tmp_path: Path, board: dict, pages: dict[str, str] | None = None, brief: dict = BRIEF) -> Path:
    deck = tmp_path / "deck"
    (deck / "svg_output").mkdir(parents=True)
    for name, data in (("storyboard", board), ("brief", brief), ("style", STYLE)):
        (deck / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False), "utf-8")
    for slide_id, svg in (pages or {}).items():
        (deck / "svg_output" / f"{slide_id}.svg").write_text(svg, "utf-8")
    return deck


def _compile(board: dict, language: str, **kwargs):
    return motion_compile.compile_motion(
        board | {"motion_language": language}, motion_compile.load_motion_language(MOTION_DIR / f"{language}.json"), **kwargs
    )


def _rows(result, slide_id: str) -> dict[str, list[dict]]:
    return {g: v["effects"] for g, v in result.animations["slides"][slide_id].get("groups", {}).items()}


HEAD = _text("headline", "80 60 900 100", 80, 130, 56, "一句话")
CUTOUT = {"id": "orb", "role": "主角", "kind": "cutout", "prompt": "orb", "placement": "hero-object"}
CARRY = {"id": "orb-2", "role": "延续", "kind": "cutout", "reuse_of": "orb", "placement": "carry"}


# ------------------------------------------------------------------ suggesting


@pytest.mark.parametrize("text,expected", [
    ("第二步，再集中", ("步", 2)), ("第 3 阶段", ("阶段", 3)), ("Step 4: ship", ("step", 4)),
    ("Q3 收入", ("季度", 3)), ("2025 年回顾", ("年", 2025)), ("第一性原理", None), ("38% 的打断", None),
])
def test_step_marker(text, expected):
    assert motion_plan.step_marker(text) == expected


def test_suggestions_follow_page_relations(tmp_path):
    kpi = _slide("05_p", "38% 不紧急", {"metric": "hero"}, copy={"headline": "38% 不紧急", "hero": "38%"})
    after = _slide("06_p", "主要来自群消息", {"headline": "hero", "badge": "secondary"})
    deck = _deck(tmp_path, _board(
        _slide("01_p", "开场", images=[CUTOUT]), _slide("02_p", "约定", images=[CARRY]),
        _slide("03_p", "第一步，静音"), _slide("04_p", "第二步，集中"), kpi, after,
        _slide("07_p", "新的一章", role="section"), _slide("08_p", "收尾"),
    ), {
        "05_p": _page(_text("metric", "80 200 600 220", 80, 380, 160, "38%")),
        "06_p": _page(HEAD, _text("badge", "1040 60 160 90", 1050, 120, 48, "38%")),
    })
    plan = motion_plan.suggest(deck)
    got = {s.slide_id: (s.transition, s.pair) for s in plan.suggestions}
    assert got == {
        "02_p": ("continuity", ("asset-orb", "asset-orb", "asset-orb")), "03_p": ("default", None), "04_p": ("advance", None),
        "05_p": ("default", None), "06_p": ("continuity", ("metric", "badge", "hero-number")), "07_p": ("section", None),
        "08_p": ("default", None),
    }
    assert motion_plan.write(deck, plan) == 7
    board = json.loads((deck / "storyboard.json").read_text("utf-8"))
    first, second = board["slides"][:2]
    assert first["morph_to_next"] == {"asset-orb": {"key": "asset-orb", "to": "asset-orb"}}
    assert first["motion"]["units"][-1] == {"id": "asset-orb", "role": "visual"}
    assert second["motion"]["units"][-1] == {"id": "asset-orb", "role": "decor"} and second["motion"]["why"]
    # A second run finds nothing left to decide.
    assert motion_plan.write(deck, motion_plan.suggest(deck)) == 0


def test_suggest_keeps_your_choice_and_limits_strong_runs(tmp_path):
    chosen = _slide("02_p", "第二步", motion={"transition": "none", "why": "需要硬切"})
    deck = _deck(tmp_path, _board(_slide("01_p", "第一步"), chosen, *(_slide(f"0{i}_p", "章", role="section") for i in range(3, 6))))
    plan = motion_plan.suggest(deck)
    assert [s.transition for s in plan.suggestions] == ["advance", "section", "section", "default"]
    motion_plan.write(deck, plan)
    board = json.loads((deck / "storyboard.json").read_text("utf-8"))
    assert board["slides"][1]["motion"]["transition"] == "none"


# ------------------------------------------------------------------ compiling


def test_morph_target_has_no_entrance_unless_downgraded():
    board = _board(
        _slide("01_p", "a", {"metric": "hero"}, morph_to_next={"metric": {"key": "n", "to": "badge"}}),
        _slide("02_p", "b", {"headline": "hero", "badge": "secondary"}, motion={"transition": "continuity"}),
    )
    assert set(_rows(_compile(board, "apple"), "02_p")) == {"headline"}
    downgraded = _compile(board, "apple", brief=BRIEF | {"delivery": {**BRIEF["delivery"], "software": "Keynote"}})
    assert set(_rows(downgraded, "02_p")) == {"headline", "badge"}


def test_pushed_pages_bring_their_content_along_and_do_not_count_as_strong():
    steps = [_slide(f"0{i}_p", "x", motion={"transition": "advance"}) for i in range(2, 6)]
    result = _compile(_board(_slide("01_p", "x"), *steps), "apple")
    assert result.animations["slides"]["03_p"]["transition"]["effect_options"] == {"direction": "left"}
    assert _rows(result, "03_p") == {} and _rows(result, "01_p")
    assert not [w for w in result.warnings if "consecutive" in w]


def test_unverified_transitions_are_reported_for_other_software():
    board = _board(_slide("01_p", "x"), _slide("02_p", "x", motion={"transition": "section"}))
    keynote = BRIEF | {"delivery": {**BRIEF["delivery"], "software": "Keynote"}}
    assert any("real device" in w for w in _compile(board, "claude", brief=keynote).warnings)
    assert not _compile(board, "claude", brief=BRIEF).warnings


def test_hero_asset_enters_then_pushes_in_slowly():
    board = _board(_slide("01_p", "x", {"headline": "hero", "asset-orb": "visual"}, hierarchy=["headline"]))
    enter, push = _rows(_compile(board, "apple"), "01_p")["asset-orb"]
    assert enter["effect"] == "entrance_fade" and push["effect"] == "emphasis_grow_shrink"
    assert push["delay"] == pytest.approx(enter["delay"] + enter["duration"]) and push["effect_options"]["size"] <= 105
    assert len(_rows(_compile(board, "material"), "01_p")["asset-orb"]) == 1


@pytest.mark.parametrize("kind,part,direction", [("bar", "r", "right"), ("column", "c", "up"), ("small-multiples", "p", "right")])
def test_chart_parts_appear_in_turn_with_the_focus_last(tmp_path, kind, part, direction):
    chart_id = f"{kind}-chart"
    deck = _deck(tmp_path, _board(_slide("01_p", "x", {chart_id: "hero"})), {"01_p": chart_kit.specimen_page(kind, STYLE)})
    rows = _rows(_compile(_board(_slide("01_p", "x", {chart_id: "hero"})), "apple", svg_dir=deck / "svg_output"), "01_p")
    parts = {g: r[0] for g, r in rows.items() if g.startswith(f"{chart_id}-{part}")}
    assert len(parts) >= 3 and all(r["effect_options"] == {"direction": direction} for r in parts.values())
    last = max(parts, key=lambda g: parts[g]["delay"])
    assert last.endswith("-focus")
    orders = [r["order"] for effects in rows.values() for r in effects]
    assert orders == list(range(1, len(orders) + 1))


def test_line_chart_is_drawn_from_the_left_as_a_whole(tmp_path):
    board = _board(_slide("01_p", "x", {"line-chart": "hero"}))
    deck = _deck(tmp_path, board, {"01_p": chart_kit.specimen_page("line", STYLE)})
    rows = _rows(_compile(board, "claude", svg_dir=deck / "svg_output"), "01_p")
    assert list(rows) == ["line-chart"] and rows["line-chart"][0]["effect"] == "entrance_wipe"
    assert rows["line-chart"][0]["effect_options"] == {"direction": "right"}


def test_rerender_with_fewer_rows_leaves_no_old_parts():
    data = {**chart_kit.SPECIMENS["bar"][1], "type": "bar", "id": "x-chart", "box": [64, 176, 1152, 400]}
    page = chart_kit.insert_group(_page(HEAD), chart_kit.render(data, STYLE).svg, "x-chart")
    short = data | {"categories": data["categories"][:3], "focus": data["categories"][0],
                    "series": [{**s, "values": s["values"][:3]} for s in data["series"]]}
    short.pop("notes", None)
    page = chart_kit.insert_group(page, chart_kit.render(short, STYLE).svg, "x-chart")
    assert page.count('id="x-chart-r') == 3 and page.count('id="x-chart"') == 1


# ------------------------------------------------------------------ lint


def _codes(deck: Path) -> list[str]:
    return [f.code for f in deck_lint.lint_deck(deck).findings if f.code in ("TRANSITION_VARIETY", "MORPH_MISSING")]


def test_lint_flags_one_kind_and_missing_morph(tmp_path):
    slides = [_slide(f"0{i}_p", f"第 {i} 页") for i in range(1, 7)]
    pages = {s["id"]: _page(HEAD) for s in slides}
    assert _codes(_deck(tmp_path / "a", _board(*slides), pages)) == ["TRANSITION_VARIETY"]
    explained = [_slide(s["id"], s["message"], motion={"why": "同一话题"}) for s in slides]
    assert _codes(_deck(tmp_path / "b", _board(*explained), pages)) == []
    # Decks from before the imagery choice are left alone.
    old = {k: v for k, v in BRIEF.items() if k != "imagery"}
    assert _codes(_deck(tmp_path / "c", _board(*slides), pages, old)) == []
    declared = [_slide("01_p", "a"), _slide("02_p", "b", motion={"transition": "continuity"})]
    assert _codes(_deck(tmp_path / "d", _board(*declared), pages)) == ["MORPH_MISSING"]
    shared = [_slide("01_p", "a", images=[CUTOUT]), _slide("02_p", "b", images=[CARRY])]
    assert _codes(_deck(tmp_path / "e", _board(*shared), pages)) == ["MORPH_MISSING"]


# ------------------------------------------------------------------ export and preview


def test_export_matches_the_plan_and_verify_notices_differences(tmp_path, capsys):
    data = {**chart_kit.SPECIMENS["column"][1], "type": "column", "id": "column-chart", "box": [80, 180, 1120, 420]}
    board = _board(
        _slide("01_kpi", "三成打断", {"metric": "hero"}, morph_to_next={"metric": {"key": "hero-number", "to": "badge"}}),
        _slide("02_chart", "来源", {"column-chart": "hero", "headline": "secondary", "badge": "secondary"},
               motion={"transition": "continuity"}),
        _slide("03_step", "第一步", motion={"transition": "advance"}),
        _slide("04_new", "新的一章", role="section", motion={"transition": "section"}),
    )
    deck = _deck(tmp_path, board, {
        "01_kpi": _page(_text("metric", "80 200 700 240", 80, 380, 160, "38%")),
        "02_chart": chart_kit.insert_group(
            _page(HEAD, _text("badge", "1040 60 160 90", 1050, 120, 48, "38%")), chart_kit.render(data, STYLE).svg, "column-chart"),
        "03_step": _page(HEAD), "04_new": _page(HEAD, role="section"),
    })
    motion_compile.compile_deck_motion(deck)
    assert engine.main(["quality-check", str(deck), "--stage", "final"]) == 0
    assert engine.main(["export", str(deck)]) == 0
    assert motion_plan.verify(deck) == []
    assert motion_plan.main(["verify", str(deck)]) == 0

    path = deck / "animations.json"
    planned = json.loads(path.read_text("utf-8"))
    planned["slides"]["03_step"]["transition"]["effect_options"]["direction"] = "right"
    planned["slides"]["04_new"]["transition"]["effect"] = "wipe"
    planned["slides"]["02_chart"]["groups"]["column-chart-c1"]["effects"][0]["delay"] = 9
    del planned["slides"]["01_kpi"]["groups"]["metric"]
    path.write_text(json.dumps(planned), "utf-8")
    problems = motion_plan.verify(deck)
    assert [p.split(":")[0] for p in problems] == ["01_kpi", "02_chart", "03_step", "04_new"]
    assert motion_plan.main(["verify", str(deck)]) == 1
    capsys.readouterr()


def test_every_effect_we_use_can_be_previewed_and_others_are_labelled():
    for path in MOTION_DIR.glob("*.json"):
        spec = json.loads(path.read_text("utf-8"))
        rows = [*spec["roles"].values(), *(r["follow"] for r in spec["roles"].values() if "follow" in r), spec["chart"]]
        assert {r["effect"] for r in rows} <= preview_motion.PREVIEWED_EFFECTS
        assert {t["effect"] for t in spec["transition"].values()} <= preview_motion.PREVIEWED_TRANSITIONS
        assert len({t["effect"] for t in spec["transition"].values()}) <= deck_lint.MAX_TRANSITION_KINDS
    assert preview_motion.NOT_PREVIEWED in preview_motion._transition_html({"effect": "vortex", "duration": 1}, "01_p")
    assert preview_motion.NOT_PREVIEWED not in preview_motion._transition_html({"effect": "reveal", "duration": 1}, "01_p")
