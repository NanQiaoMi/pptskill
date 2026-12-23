"""PR T: defects found by redrawing three real decks."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT / "skill" / "deck-designer" / "scripts", ROOT / "evals"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import asset_kit  # noqa: E402
import asset_plan  # noqa: E402
import chart_kit  # noqa: E402
import style_registry  # noqa: E402
import deck_lint  # noqa: E402
import fonts  # noqa: E402
import motion_plan  # noqa: E402
import preview_motion  # noqa: E402
import run_eval  # noqa: E402

STYLE = json.loads((chart_kit.PRESET_DIR / "swiss-data.json").read_text("utf-8"))


def _page(*groups: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720" '
        'data-pptx-page-role="content">\n' + "\n".join(groups) + "\n</svg>\n"
    )


def _text(group: str, x: int, y: int, size: int, value: str, extra: str = "", bounds: str = "80 100 600 80") -> str:
    return (
        f'<g id="{group}" {extra} data-pptx-bounds="{bounds}"><text x="{x}" y="{y}" font-size="{size}" '
        f'fill="#111111">{value}</text></g>'
    )


def test_carried_asset_sits_inside_the_running_header_and_footer(tmp_path: Path) -> None:
    image = Image.new("RGBA", (300, 240), (0, 0, 0, 0))
    ImageDraw.Draw(image).rectangle((0, 0, 299, 239), fill=(160, 60, 40, 255))
    image.save(tmp_path / "plane.png")
    header = _text("masthead", 84, 72, 16, "刊名", 'data-pptx-role="header"', "84 44 1112 48").replace(
        "</g>", '<rect x="84" y="88" width="1112" height="1" fill="#C9BFA9"/></g>'
    )
    footer = _text("folio", 84, 658, 16, "页脚", 'data-pptx-role="footer"', "84 628 1112 40").replace(
        "</g>", '<rect x="84" y="628" width="1112" height="1" fill="#C9BFA9"/></g>'
    )
    page = asset_kit.read_page(_page(header, _text("quote", 84, 410, 120, "慢是分寸"), footer))
    asset = asset_kit.Asset(tmp_path / "plane.png")
    left, top, right, bottom = asset.visible_box(asset_kit.carry(asset, page, earlier_height=400).frame)
    assert left > 640 and right <= 1201
    assert 92 < top and bottom < 628


def test_style_supplies_the_shared_direction_when_the_deck_has_none() -> None:
    style = {"preset": "cn-launch-stage"}
    assert asset_plan.shared_direction({}, style) == style_registry.kit("cn-launch-stage").set_direction != ""
    assert asset_plan.shared_direction({"imagery": {"set_direction": "own light"}}, style) == "own light"
    assert asset_plan.shared_direction({}, {}) == ""


def test_chart_labels_do_not_count_as_page_type_sizes() -> None:
    sizes = (("headline", 44), ("metric", 136), ("note", 22), ("chart", 26), ("price-chart-c1", 30))
    root = ET.fromstring(_page(*(_text(g, 80, 160, s, "字") for g, s in sizes)))
    assert deck_lint._distinct_font_sizes(root) == {44, 136, 22}


@pytest.mark.parametrize(("group", "suffix"), [("asset-orb", "img"), ("texture", "noimg")])
def test_a_placed_asset_shapes_the_page_but_a_texture_does_not(group: str, suffix: str) -> None:
    root = ET.fromstring(
        _page(f'<g id="{group}" data-pptx-role="decoration"><image href="x.png" x="700" y="100" width="400" height="400"/></g>')
    )
    assert deck_lint._svg_structural_signature(root, [], [], (1280.0, 720.0)).endswith(":" + suffix)


def test_the_turn_is_in_the_story_not_after_the_cover(tmp_path: Path) -> None:
    def slide(slide_id: str, role: str, feeling: str) -> dict:
        return {"id": slide_id, "role": role, "archetype": "statement", "message": slide_id, "images": [],
                "design_intent": {"feeling": feeling}, "motion": {"units": [], "transition": "default"}}

    board = {"slides": [slide("a", "cover", "好奇"), slide("b", "content", "震撼"),
                        slide("c", "content", "释然"), slide("d", "content", "震撼")]}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [s.transition for s in motion_plan.suggest(tmp_path).suggestions] == ["default", "default", "section"]


def _preview_deck(tmp_path: Path) -> Path:
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "svg_output" / "01.svg").write_text(_page(_text("headline", 80, 160, 44, "慢一点 12")), "utf-8")
    (tmp_path / "style.json").write_text(json.dumps(STYLE), "utf-8")
    (tmp_path / "animations.json").write_text('{"version": 1, "slides": {}}', "utf-8")
    return tmp_path


def test_preview_inlines_the_deck_fonts(tmp_path: Path) -> None:
    deck = _preview_deck(tmp_path)
    if not fonts.resolve(deck).fonts:
        pytest.skip("local .fonts/ not fetched")
    page = preview_motion.build_motion_preview(deck).read_text("utf-8")
    assert "font-family:'Source Han Sans SC'" in page and "data:font/ttf;base64," in page
    assert "file://" not in page and len(page) < 3_000_000


def test_preview_still_works_without_fonts(tmp_path: Path, monkeypatch, capsys) -> None:
    deck = _preview_deck(tmp_path)

    def broken(*_args, **_kwargs):
        raise OSError("no fonts")

    monkeypatch.setattr(fonts, "build_embedded_font_css", broken)
    page = preview_motion.build_motion_preview(deck).read_text("utf-8")
    assert "@font-face" not in page and "__DECK_FONTS__" not in page
    assert "system fonts" in capsys.readouterr().err


def test_blind_visual_only_skips_cases_without_pictures(tmp_path: Path) -> None:
    for side in ("old", "new"):
        for case in ("pic", "words"):
            folder = tmp_path / side / case
            folder.mkdir(parents=True)
            (folder / "storyboard.json").write_text('{"slides": []}', "utf-8")
            if case == "pic" or side == "new":
                (folder / "contact_sheet.png").write_bytes(b"png")
    out = tmp_path / "blind"
    args = ["blind", str(tmp_path / "old"), str(tmp_path / "new"), "--out", str(out)]
    assert run_eval.main([*args, "--visual-only"]) == 0
    assert set(json.loads((out / "blind_key.json").read_text("utf-8"))) == {"pic"}
    assert re.findall(r"<h2>(.*?)</h2>", (out / "blind.html").read_text("utf-8")) == ["1. pic"]
