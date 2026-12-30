"""PR U: what a picture says — suggestions, drawings, variants by idea, lint and review."""

from __future__ import annotations

import json
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import chart_kit
import deck_lint
import engine
import idea_kit
import page_variants
import page_visuals
import pytest
import visual_idea
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "samples" / "async-essay"
PRESETS = {n: json.loads((chart_kit.PRESET_DIR / f"{n}.json").read_text("utf-8")) for n in chart_kit.FLAGSHIPS}
SWISS = PRESETS["swiss-data"]
BOX = [64, 184, 1152, 408]
HAS_FONTS = (ROOT / ".fonts").is_dir()
IDEAS = [
    {"meaning": "说的是停顿", "image": "线断开一段", "why": "空当就是停顿"},
    {"meaning": "说的是重量", "image": "线被压塌", "why": "塌处就是负担"},
]


def _paths(svg: str) -> list[list[tuple[float, float]]]:
    root = ET.fromstring(f"<svg>{svg}</svg>")
    return [page_visuals.path_points(e.get("d") or "") for e in root.iter("path")]


# ---------------------------------------------------------------- drawings


@pytest.mark.parametrize("raw,marks", [
    ({"count": 1200, "origin": True}, 1200), ({"count": 412, "marked": 38}, 412), ({"count": 20}, 20), ({"count": 3000}, 3000)])
def test_crowd_draws_exactly_the_number(raw, marks):
    svg = idea_kit.render({"recipe": "crowd", "box": BOX, **raw}, SWISS)
    assert svg.count("Z") == marks
    if raw.get("marked"):
        assert next(e for e in ET.fromstring(svg).iter("path") if e.get("fill") == SWISS["palette"]["accent"]).get("d").count("Z") == 38


@pytest.mark.parametrize("raw", [
    {"recipe": "crowd", "count": 1200, "origin": True}, {"recipe": "edge", "gap": [0.28, 0.5]},
    {"recipe": "field", "pulls": [{"x": 0.3, "value": -7, "focus": True}, {"x": 0.7, "value": 48}]}])
def test_drawings_stay_in_their_box(raw):
    x, y, w, h = BOX
    for points in _paths(idea_kit.render({"box": BOX, **raw}, SWISS)):
        assert all(x - 1 <= px <= x + w + 1 and y - 1 <= py <= y + h + 1 for px, py in points)


@pytest.mark.parametrize("pulls", [
    [{"x": 0.6, "value": -1}], [{"x": 0.2, "value": -5}, {"x": 0.5, "value": 5}, {"x": 0.8, "value": -5}],
    [{"x": 0.1, "value": 3}, {"x": 0.25, "value": 3}]])
def test_field_lines_never_cross(pulls):
    svg = idea_kit.render({"recipe": "field", "box": BOX, "pulls": pulls}, SWISS)
    lines = [page_visuals.path_points("M" + d) for d in ET.fromstring(svg).find("path").get("d").split("M")[1:]]
    ends = [[p[1] for p in line[::3]] for line in lines]
    assert all(b > a for above, below in zip(ends, ends[1:]) for a, b in zip(above, below))


def test_edge_leaves_room_for_the_words_and_rerenders_in_place():
    raw = {"recipe": "edge", "box": BOX, "gap": [0.3, 0.6]}
    svg = idea_kit.render(raw, SWISS)
    groups = [[float(v) for v in g.get("data-pptx-bounds").split()] for g in ET.fromstring(f"<svg>{svg}</svg>")]
    assert groups[1][0] - (groups[0][0] + groups[0][2]) > 0.25 * BOX[2]
    page = chart_kit.insert_group("<svg>\n</svg>\n", svg, "idea-diagram")
    assert chart_kit.insert_group(page, svg, "idea-diagram").count("<g ") == 2


@pytest.mark.parametrize("raw,hint", [
    ({"recipe": "crowd", "count": 5}, "20"), ({"recipe": "crowd", "count": 100, "marked": 100}, "marked"),
    ({"recipe": "crowd", "count": 3000, "box": [0, 0, 160, 120]}, "太小"),
    ({"recipe": "field", "pulls": [{"x": 0.5, "value": 0}]}, "0"),
    ({"recipe": "field", "pulls": [{"x": 0.5, "value": 1}, {"x": 0.55, "value": 1}]}, "0.15"),
    ({"recipe": "field", "pulls": [{"x": 0.5, "value": "big"}]}, "数字"),
    ({"recipe": "edge", "gap": [0.6, 0.3]}, "gap"), ({"recipe": "unfinished", "char": "永久", "missing": "top"}, "一个字"),
    ({"recipe": "linework", "image": "none.png"}, "找不到"), ({"recipe": "nope"}, "unknown"),
    ({"recipe": "crowd", "count": 50, "id": "chart"}, "-diagram"), ({"recipe": "crowd", "count": 50, "box": [1000, 0, 500, 300]}, "页面")])
def test_impossible_requests_say_what_to_change(raw, hint):
    with pytest.raises(idea_kit.IdeaError, match=hint):
        idea_kit.render({"box": BOX, **raw}, SWISS)


def test_linework_follows_the_tone_and_does_not_stretch(tmp_path):
    image = Image.new("L", (800, 400), 255)
    image.paste(0, (300, 100, 500, 300))  # a black square in the middle
    image.save(tmp_path / "a.png")
    svg = idea_kit.render({"recipe": "linework", "box": [0, 0, 600, 600], "image": "a.png"}, SWISS, root=tmp_path)
    points = [p for line in _paths(svg) for p in line]
    width = max(p[0] for p in points) - min(p[0] for p in points)
    height = max(p[1] for p in points) - min(p[1] for p in points)
    assert width == pytest.approx(300, abs=25) and height == pytest.approx(300, abs=25)


@pytest.mark.skipif(not HAS_FONTS, reason="open fonts not fetched")
@pytest.mark.parametrize("preset", ["swiss-data", "editorial-magazine"])
def test_unfinished_drops_one_stroke_and_refuses_joined_characters(preset):
    serif = preset == "editorial-magazine"
    pieces, _em = idea_kit.glyph_pieces(idea_kit._font_file(serif), "心")
    svg = idea_kit.render({"recipe": "unfinished", "box": BOX, "char": "心", "missing": "right"}, PRESETS[preset])
    assert len(pieces) == 4 and svg.count("<path") == 3 and svg.count("<rect") == 1
    with pytest.raises(idea_kit.IdeaError, match="连在一起"):
        idea_kit.render({"recipe": "unfinished", "box": BOX, "char": "口", "missing": "right"}, PRESETS[preset])


# ---------------------------------------------------------------- suggestions


def _ways(message: str, excerpt: str = "") -> list[str]:
    return [w["key"] for w in visual_idea.suggest_page({"message": message, "content_units": ["u1"]}, {"u1": {"excerpt": excerpt}})]


@pytest.mark.parametrize("message,excerpt,first", [
    ("末位 38 家门店拖累了整体", "", "drag"), ("一封邮件会发给 1,200 人", "", "reach"),
    ("在不可逆的动作之前停下来", "", "edge"), ("离目标还差一点", "", "missing"), ("堂食在失血", "同比下降 6.8%", "sink")])
def test_the_relation_in_the_text_picks_the_way(message, excerpt, first):
    assert _ways(message, excerpt)[0] == first


def test_counting_pictures_need_a_countable_number_and_plain_pages_get_nothing():
    assert "reach" not in _ways("这封邮件会发给所有人") and "reach" not in _ways("覆盖 7 个百分点")
    assert _ways("我们的团队") == []


# ---------------------------------------------------------------- storyboard, lint, variants


@pytest.fixture
def deck(tmp_path: Path) -> Path:
    target = tmp_path / "deck"
    shutil.copytree(SAMPLE, target, ignore=shutil.ignore_patterns("exports", "snapshots", "backup", "variants"))
    return target


def _board(deck: Path) -> dict:
    return json.loads((deck / "storyboard.json").read_text("utf-8"))


def _give_idea(deck: Path, index: int) -> str:
    board = _board(deck)
    slide = board["slides"][index]
    slide["design_intent"] = {"focal": "焦点", "feeling": "专注", "reading_path": "hero→support",
                              "whitespace": "balanced", **(slide.get("design_intent") or {}), "visual_idea": IDEAS[0]}
    (deck / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), encoding="utf-8")
    return slide["id"]


def _codes(deck: Path) -> list[str]:
    return [f.code for f in deck_lint.lint_deck(deck).findings]


def test_cover_without_an_idea_is_noticed_only_when_the_deck_uses_ideas(deck):
    board = _board(deck)  # the sample has ideas of its own: start from a deck without any
    for slide in board["slides"]:
        (slide.get("design_intent") or {}).pop("visual_idea", None)
    (deck / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), encoding="utf-8")
    assert "IDEA_MISSING" not in _codes(deck)
    _give_idea(deck, 2)
    assert _codes(deck).count("IDEA_MISSING") == 1
    _give_idea(deck, 0)
    assert "IDEA_MISSING" not in _codes(deck)


def test_a_drawing_made_of_paths_is_not_an_empty_band(tmp_path):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">'
           + idea_kit.render({"recipe": "crowd", "count": 400, "box": BOX}, SWISS) + "</svg>")
    spans = deck_lint._content_y_spans(ET.fromstring(svg), [], [])
    assert spans and min(s[0] for s in spans) < 230 and max(s[1] for s in spans) > 540


def test_ideas_become_drafts_and_the_choice_reaches_the_storyboard(deck, monkeypatch):
    monkeypatch.setattr(page_variants.deck_lint, "lint_deck", lambda *a, **k: type("R", (), {"findings": []})())
    monkeypatch.setattr(page_variants.engine, "quality_check", lambda d: {"ok": True})
    slide_id = _give_idea(deck, 1)
    source = deck / "ideas.json"
    source.write_text(json.dumps({slide_id: IDEAS}, ensure_ascii=False), encoding="utf-8")
    page = page_variants.prepare_ideas(deck, source)["pages"][0]
    assert [d["file"] for d in page["drafts"]] == [f"{slide_id}/idea-a.svg", f"{slide_id}/idea-b.svg"]
    present = (deck / "svg_output" / f"{slide_id}.svg").read_text("utf-8")
    for draft in page["drafts"]:
        (deck / "variants" / draft["file"]).write_text(present, encoding="utf-8")
    page_variants.check_pages(deck, [page], shoot=False)
    assert page["drafts"][0]["problems"] == [] and "太像" in page["drafts"][1]["problems"][0]

    before = _board(deck)["slides"][1]
    (deck / "variants" / page["drafts"][0]["file"]).unlink()  # leaves B as the only drawing
    assert page_variants.choose(deck, [f"{slide_id}=B"])["chosen"][0]["letter"] == "B"
    after = _board(deck)["slides"][1]
    assert after["design_intent"]["visual_idea"] == IDEAS[1]
    assert after.get("composition") == before.get("composition")


def test_an_idea_draft_must_keep_the_headline_and_hero():
    slide = {"copy": {"headline": "好的慢，会告诉你后果", "hero": "1,200 人"}}
    page = '<svg><g font-size="40"><text>好的慢，会告诉你后果</text><text font-size="120">1,200<tspan>人</tspan></text></g></svg>'
    root = ET.fromstring(page)
    assert page_variants._missing_copy(slide, root) == []
    assert page_variants._missing_copy({"copy": {"hero": "900 人"}}, root) == ["900 人"]
    bare = page_variants._without_copy(root)
    assert "1,200" in bare and "后果" not in bare
    real = page_variants._without_copy(ET.fromstring(page.replace("<svg>", '<svg xmlns="http://www.w3.org/2000/svg">')))
    assert real.startswith("<svg xmlns=")  # a prefixed root would render as plain text


@pytest.mark.parametrize("ideas,hint", [
    (IDEAS[:1], "2–3"), ([IDEAS[0], {"meaning": "x"}], "image"), ([IDEAS[0], {**IDEAS[1], "source_unit": "u99"}], "u99"),
    ([IDEAS[0], {**IDEAS[1], "composition": "nope"}], "nope"), ([IDEAS[0], {**IDEAS[1], "mood": "x"}], "mood")])
def test_unusable_ideas_are_refused_with_the_reason(deck, ideas, hint):
    slide_id = _give_idea(deck, 1)
    (deck / "ideas.json").write_text(json.dumps({slide_id: ideas}, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError, match=hint):
        page_variants.prepare_ideas(deck, deck / "ideas.json")


def test_commands(deck, capsys):
    slide_id = _give_idea(deck, 1)
    assert engine.main(["suggest-ideas", str(deck), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["pages"]
    assert engine.main(["suggest-ideas", str(deck), "--slides", slide_id]) == 0
    assert "只是方向" in capsys.readouterr().out
