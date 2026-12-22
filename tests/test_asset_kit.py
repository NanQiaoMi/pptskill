"""PR R: computed placement of transparent assets, reuse across pages, and the asset look rules."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "skill" / "deck-designer" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import asset_kit as kit  # noqa: E402
import asset_plan  # noqa: E402
import deck_lint  # noqa: E402
import image_pipeline  # noqa: E402
import validate  # noqa: E402

TITLE = '<g id="headline" data-pptx-bounds="80 260 520 90"><text x="80" y="330" font-size="64">安静还给你</text></g>'
NUMBER = '<g id="metric" data-pptx-bounds="80 200 500 230"><text x="80" y="370" font-size="170" font-weight="900">38%</text></g>'
PHOTO = (
    '<g id="photo" data-pptx-bounds="560 90 640 480"><image href="../images/pic.jpg" x="560" y="90" '
    'width="640" height="480"/></g>'
)
FOOTER = '<g id="footer" data-pptx-role="footer" data-pptx-bounds="80 640 400 30"><text x="80" y="660" font-size="16">页脚</text></g>'


def _svg(*groups: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720">\n'
        '  <rect id="bg" data-pptx-role="background" width="1280" height="720" fill="#07090F"/>\n  '
        + "\n  ".join(groups) + "\n</svg>\n"
    )


def _png(path: Path, *, ring: bool = False, color=(90, 200, 230, 255), size=(400, 500)) -> Path:
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    draw, box = ImageDraw.Draw(image), (20, 20, size[0] - 20, size[1] - 20)
    draw.ellipse(box, outline=color, width=40) if ring else draw.ellipse(box, fill=color)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)
    return path


def _style(preset: str) -> dict:
    return json.loads((ROOT / f"skill/deck-designer/references/style-presets/{preset}.json").read_text("utf-8"))


def _place(tmp_path: Path, recipe: str, *groups: str, preset: str = "cn-launch-stage", **kwargs):
    asset = _png(tmp_path / "images" / "orb.png")
    svg, spot = kit.place_on_page(_svg(*groups), {"id": "orb"}, asset, recipe, _style(preset), **kwargs)
    return svg, spot, kit.Asset(asset).visible_box(spot.frame)


def _clear_of_text(svg: str, seen: kit.Box) -> bool:
    return all(kit._distance(seen, box) > 0 for box in kit.read_page(svg).texts)


def test_hero_object_fills_the_free_side(tmp_path: Path) -> None:
    svg, spot, seen = _place(tmp_path, "hero-object", TITLE, FOOTER)
    assert seen[3] - seen[1] >= 400 and _clear_of_text(svg, seen)
    title = kit.read_page(svg).lines[0]
    left, right = seen[0] - title.right, 1280 - seen[2]
    assert left > 24 and abs(left - right) < 80  # centred in the space beside the text
    # Behind the content, one decoration group, still valid XML with the PNG's ratio.
    ids = [g.get("id") for g in ET.fromstring(svg) if g.tag.endswith("}g")]
    assert ids == ["asset-orb-glow", "asset-orb", "headline", "footer"]
    assert (spot.frame[2] - spot.frame[0]) / (spot.frame[3] - spot.frame[1]) == pytest.approx(400 / 500)


def test_hero_object_stays_below_a_giant_number(tmp_path: Path) -> None:
    svg, _, seen = _place(tmp_path, "hero-object", NUMBER)
    number = kit.read_page(svg).lines[0]
    assert seen[3] - seen[1] <= 3.2 * (number.bottom - number.top) + 1


def test_glow_only_where_the_style_allows_it(tmp_path: Path) -> None:
    assert "radialGradient" in _place(tmp_path, "hero-object", TITLE)[0]
    for preset in ("keynote-apple", "editorial-magazine"):
        assert "radialGradient" not in _place(tmp_path, "hero-object", TITLE, preset=preset)[0]
    lit = '<defs><radialGradient id="stage"/></defs>'
    assert "radialGradient id=\"asset-orb-light" not in _place(tmp_path, "hero-object", lit, TITLE)[0]


def test_corner_bleeds_away_from_the_text(tmp_path: Path) -> None:
    _, _, seen = _place(tmp_path, "corner-bleed", TITLE)
    assert seen[2] > 1280 and (seen[1] < 0 or seen[3] > 720)
    assert (seen[2] - 1280) / (seen[2] - seen[0]) == pytest.approx(0.25, abs=0.01)


def test_title_backing_is_faint_and_behind(tmp_path: Path) -> None:
    svg, spot, seen = _place(tmp_path, "title-backing", TITLE)
    assert spot.opacity <= deck_lint.CUTOUT_OVER_TEXT_MAX_OPACITY
    assert not _clear_of_text(svg, seen)
    assert svg.index("asset-orb") < svg.index('id="headline"') and 'opacity="0.3"' in svg
    assert _place(tmp_path, "title-backing", TITLE, preset="editorial-magazine")[1].opacity < spot.opacity


def test_beside_number_matches_its_height(tmp_path: Path) -> None:
    svg, _, seen = _place(tmp_path, "beside-number", NUMBER)
    number = kit.read_page(svg).lines[0]
    assert seen[0] > number.right
    assert (seen[1] + seen[3]) / 2 == pytest.approx((number.top + number.bottom) / 2, abs=1)
    with pytest.raises(kit.PlacementError, match="大数字"):
        _place(tmp_path, "beside-number", TITLE)


def test_overlap_sits_in_front_of_the_photo_edge(tmp_path: Path) -> None:
    svg, _, seen = _place(tmp_path, "overlap", PHOTO, '<g id="t" data-pptx-bounds="80 200 300 80"><text x="80" y="260" font-size="40">少了</text></g>')
    assert svg.index('id="photo"') < svg.index("asset-orb") < svg.index('id="t"')
    inside = max(0, min(seen[2], 1200) - max(seen[0], 560)) / (seen[2] - seen[0])
    assert inside == pytest.approx(0.6, abs=0.02)
    with pytest.raises(kit.PlacementError, match="照片"):
        _place(tmp_path, "overlap", TITLE)


def test_outline_not_rectangle_decides(tmp_path: Path) -> None:
    ring = kit.Asset(_png(tmp_path / "ring.png", ring=True))
    frame = (0.0, 0.0, 400.0, 500.0)
    assert not ring.touches(frame, (150, 200, 250, 300))  # text inside the ring is fine
    assert ring.touches(frame, (0, 200, 60, 300))
    assert not ring.touches(frame, (0, 0, 20, 20))


def test_full_page_reports_why(tmp_path: Path) -> None:
    rows = "".join(f'<text x="60" y="{y}" font-size="40">{"满" * 29}</text>' for y in range(60, 720, 50))
    for recipe in ("hero-object", "corner-bleed"):
        with pytest.raises(kit.PlacementError):
            _place(tmp_path, recipe, f'<g id="all" data-pptx-bounds="0 0 1280 720">{rows}</g>')


# ------------------------------------------------------------------ deck level


def _slide(slide_id: str, archetype: str, images: list[dict], **extra) -> dict:
    return {
        "id": slide_id, "role": "content", "archetype": archetype, "message": "少做一件事", "content": {},
        "hierarchy": ["headline"], "density": "breathing", "images": images,
        "motion": {"units": [], "transition": "default"}, **extra,
    }


def _deck(tmp_path: Path, slides: list[dict], pages: dict[str, str], *, imagery: str | None = "auto", board=None) -> Path:
    deck = tmp_path / "deck"
    (deck / "svg_output").mkdir(parents=True)
    data = {"deck": "d", "canvas": "ppt169", "motion_language": "apple", "slides": slides, **(board or {})}
    assert validate.validate_data("storyboard", data).ok, validate.validate_data("storyboard", data).errors
    for name, value in (
        ("storyboard", data), ("style", _style("cn-launch-stage")), ("brief", {"imagery": imagery} if imagery else {}),
    ):
        (deck / f"{name}.json").write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    for name, svg in pages.items():
        (deck / "svg_output" / f"{name}.svg").write_text(svg, encoding="utf-8")
    return deck


ORB = {"id": "orb", "role": "hero-cutout", "kind": "cutout", "prompt": "glass orb"}
CARRY = {"id": "orb-2", "role": "carried-cutout", "kind": "cutout", "reuse_of": "orb", "placement": "carry"}


def _two_pages(tmp_path: Path, **kwargs) -> Path:
    deck = _deck(
        tmp_path,
        [_slide("01_close", "closing-cta", [ORB]), _slide("02_next", "three-pillar", [CARRY])],
        {"01_close": _svg(TITLE), "02_next": _svg(TITLE)}, **kwargs,
    )
    _png(deck / "images" / "orb.png")
    return deck


def test_deck_placement_repeats_cleanly_and_carries_the_asset(tmp_path: Path) -> None:
    deck = _two_pages(tmp_path)
    first = kit.place_deck(deck)
    assert first["ok"], first["errors"]
    assert [p["recipe"] for p in first["placed"]] == ["hero-object", "carry"]
    assert {p["group_id"] for p in first["placed"]} == {"asset-orb"}
    assert first["placed"][1]["height"] < 0.6 * first["placed"][0]["height"]
    pages = [(deck / "svg_output" / f"{n}.svg").read_text("utf-8") for n in ("01_close", "02_next")]
    assert kit.place_deck(deck) == first
    assert pages == [(deck / "svg_output" / f"{n}.svg").read_text("utf-8") for n in ("01_close", "02_next")]
    # Only the later page: the earlier size is read from the drawn page.
    assert kit.place_deck(deck, slides="02")["placed"] == first["placed"][1:]
    assert not [f for f in deck_lint.lint_deck(deck).findings if f.code.startswith(("ASSET_", "CUTOUT_"))]


def test_missing_file_and_fallback_are_reported(tmp_path: Path) -> None:
    deck = _two_pages(tmp_path)
    fallback = kit.place_deck(deck, slides="01", recipes={"01": "beside-number"})
    assert fallback["placed"][0]["recipe"] == "corner-bleed" and "beside-number" in fallback["placed"][0]["notes"][0]
    (deck / "images" / "orb.png").unlink()
    result = kit.place_deck(deck)
    assert not result["ok"] and "还没生成" in result["errors"][0]["problem"]


def test_reused_slot_is_not_generated_again(tmp_path: Path) -> None:
    deck = _two_pages(tmp_path)
    assert [i.image_id for i in image_pipeline.build_image_plan(deck)] == ["orb"]
    assert asset_plan.slot_problems(deck) == []
    board = json.loads((deck / "storyboard.json").read_text("utf-8"))
    board["slides"][1]["images"][0]["reuse_of"] = "ghost"
    (deck / "storyboard.json").write_text(json.dumps(board), encoding="utf-8")
    with pytest.raises(ValueError, match="no earlier slide"):
        image_pipeline.build_image_plan(deck)


def test_suggest_carries_an_asset_to_the_next_page(tmp_path: Path) -> None:
    slides = [_slide("01_a", "statement", []), _slide("02_b", "three-pillar", []), _slide("03_c", "table-matrix", []),
              _slide("04_d", "table-matrix", [])]
    deck = _deck(tmp_path, slides, {}, imagery="auto")
    style = _style("cn-launch-stage")
    (deck / "style.json").write_text(json.dumps(style), encoding="utf-8")
    slides[0]["archetype"] = "callout-focus"  # cutout page, no photo fit
    (deck / "storyboard.json").write_text(json.dumps({"slides": slides}), encoding="utf-8")
    plan = asset_plan.suggest_assets(deck)
    assert [(s.slide_id, s.entry["placement"]) for s in plan.suggestions] == [("01_a", "corner-bleed"), ("02_b", "carry")]
    assert plan.suggestions[1].entry["reuse_of"] == plan.suggestions[0].entry["id"]


def _codes(deck: Path) -> list[str]:
    return [f.code for f in deck_lint.lint_deck(deck).findings if f.code.startswith(("ASSET_", "CUTOUT_"))]


def _image(name: str, box: str) -> str:
    x, y, w, h = box.split()
    return (
        f'<g id="asset-{name}" data-pptx-role="decoration" data-pptx-bounds="{box}">'
        f'<image href="../images/{name}.png" x="{x}" y="{y}" width="{w}" height="{h}"/></g>'
    )


def test_look_rules(tmp_path: Path) -> None:
    def deck_with(name: str, box: str, color=(90, 200, 230, 255), imagery="auto") -> Path:
        deck = _deck(tmp_path / name, [_slide("01_a", "statement", [ORB])], {"01_a": _svg(_image("orb", box), TITLE)}, imagery=imagery)
        _png(deck / "images" / "orb.png", color=color)
        return deck

    assert _codes(deck_with("ok", "800 100 320 400")) == []
    assert _codes(deck_with("small", "800 100 64 80")) == ["ASSET_TOO_SMALL"]
    assert _codes(deck_with("dark", "800 100 320 400", color=(12, 14, 20, 255))) == ["ASSET_LOW_CONTRAST"]
    assert _codes(deck_with("old", "800 100 64 80", imagery=None)) == []


def test_set_rule_counts_different_assets(tmp_path: Path) -> None:
    slides = [_slide("01_a", "statement", [ORB]), _slide("02_b", "statement", [{**ORB, "id": "cube"}])]
    pages = {"01_a": _svg(_image("orb", "800 100 320 400"), TITLE), "02_b": _svg(_image("cube", "800 100 320 400"), TITLE)}
    for name, board, expected in (
        ("mixed", None, ["ASSET_SET_MIXED"]),
        ("style", None, []),
        ("shared", {"imagery": {"set_direction": "Shared set: smoked glass"}}, []),
    ):
        deck = _deck(tmp_path / name, slides, pages, board=board)
        _png(deck / "images" / "orb.png")
        _png(deck / "images" / "cube.png")
        if name == "mixed":  # a custom style brings no shared material and light of its own
            style = json.loads((deck / "style.json").read_text("utf-8")) | {"preset": "custom"}
            (deck / "style.json").write_text(json.dumps(style, ensure_ascii=False), "utf-8")
        assert _codes(deck) == expected


def test_text_inside_a_ring_is_not_covered(tmp_path: Path) -> None:
    label = '<g id="t" data-pptx-bounds="930 280 80 50"><text x="935" y="310" font-size="24">安静</text></g>'
    deck = _deck(tmp_path, [_slide("01_a", "statement", [ORB])], {"01_a": _svg(_image("orb", "800 100 320 400"), label)})
    _png(deck / "images" / "orb.png", ring=True)
    assert "CUTOUT_OVER_TEXT" not in _codes(deck)
    _png(deck / "images" / "orb.png")
    assert "CUTOUT_OVER_TEXT" in _codes(deck)
