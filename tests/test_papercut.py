"""M14 PR N6: the papercut style: a few big hand-cut sheets, with lengths and areas that are exact."""

from __future__ import annotations

import json
import math
import random
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import chart_kit
import deck_lint
import pytest
import style_recommend
import style_registry
import texture_kit
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/papercut"
STYLE = style_registry.read_preset("papercut")
FIVE = {"#FBF1DE", "#F7B731", "#E2452C", "#1F6A4B", "#1B2742"}
ORDER = {
    "cover-hero": "cover", "section-break": "section", "statement": "content", "big-kpi": "content",
    "data-spotlight": "content", "two-column-compare": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"
ROAD = [{"name": "有树荫", "value": 270, "label": "270 米"}, {"name": "没有树荫", "value": 530, "label": "530 米"}]


def _group(style: dict = STYLE, **raw) -> ET.Element:
    return ET.fromstring(texture_kit.render({"box": [72, 300, 1136, 112], "material": "scissor", **raw}, style))


def _rings(d: str) -> list[list[tuple[float, float]]]:
    return [[(float(a), float(b)) for a, b in re.findall(r"(-?[\d.]+) (-?[\d.]+)", part)] for part in d.split("M")[1:]]


# ---------------------------------------------------------------- exemplars


def test_exemplars_are_complete_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = ET.parse(PAGES / f"{name}.svg").getroot()
        shapes = [e for e in root.iter() if e.tag.removeprefix(SVG) in {"path", "rect", "circle", "line", "polygon"}]
        assert len(shapes) <= 60, name


def test_five_colours_and_no_outlines() -> None:
    for page in PAGES.glob("*.svg"):
        root = ET.parse(page).getroot()
        assert {e.get("fill") for e in root.iter() if e.get("fill")} <= FIVE, page.stem
        assert not any(e.get("stroke") or e.get("filter") or e.get("opacity") for e in root.iter()), page.stem
        assert {t.get("fill") for t in root.iter(f"{SVG}text")} <= {"#1B2742", "#FBF1DE"}, page.stem


def test_exemplar_deck_has_no_findings(tmp_path: Path) -> None:
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "style.json").write_text(json.dumps(STYLE, ensure_ascii=False), "utf-8")
    slides = []
    for number, (name, role) in enumerate(ORDER.items(), 1):
        slide = f"{number:02d}_{name}"
        shutil.copy(PAGES / f"{name}.svg", tmp_path / "svg_output" / f"{slide}.svg")
        root = ET.parse(PAGES / f"{name}.svg").getroot()
        ids = [g.get("id") for g in root.findall(f"{SVG}g") if g.get("data-pptx-role") is None]
        slides.append({
            "id": slide, "role": role, "archetype": name, "message": name, "content": {}, "hierarchy": ids, "images": [],
            "density": "anchor" if role != "content" else "breathing",
            "motion": {"units": [{"id": i, "role": "hero" if not n else "secondary"} for n, i in enumerate(ids)], "transition": "default"},
        })
    board = {"deck": "papercut", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- scissors


def test_snips_are_straight_uneven_and_close_to_the_outline() -> None:
    cut = texture_kit.snip(texture_kit.circle(0, 0, 200, 360), random.Random(1), 40)
    sides = [math.dist(a, b) for a, b in zip(cut, cut[1:] + cut[:1])]
    assert 20 <= len(cut) <= 45 and max(sides) > 1.6 * min(sides)
    assert all(abs(math.hypot(x, y) - 200) < 4 for x, y in cut)


def test_an_open_cut_keeps_its_ends() -> None:
    line = [(float(i), 0.0) for i in range(300)]
    cut = texture_kit.snip(line, random.Random(3), 40, closed=False)
    assert cut[0] == line[0] and cut[-1] == line[-1]


@pytest.mark.parametrize("share", [0.03, 0.08, 0.24, 0.34, 0.5, 0.6])
def test_the_cut_off_piece_has_the_stated_share(share: float) -> None:
    group = _group(box=[100, 100, 500, 500], share=share, angle=-40)
    rest, piece = (sum(texture_kit.area(r) for r in _rings(p.get("d"))) for p in group.iter("path"))
    assert piece / (rest + piece) == pytest.approx(share, abs=0.004)
    for path in group.iter("path"):
        assert all(98 <= x <= 602 and 98 <= y <= 602 for ring in _rings(path.get("d")) for x, y in ring)


@pytest.mark.parametrize("preset", style_registry.flagships())
def test_strip_lengths_are_exact(preset: str) -> None:
    group = _group(style_registry.read_preset(preset), items=ROAD, focus="没有树荫")
    lengths = []
    for path in group.iter("path"):
        ring = _rings(path.get("d"))[0]
        lengths.append((ring[2][0] + ring[3][0]) / 2 - (ring[0][0] + ring[5][0]) / 2)  # half way up
    assert lengths[1] / lengths[0] == pytest.approx(530 / 270, rel=0.002)
    assert [t.text for t in group.iter("text")] == ["有树荫 270 米", "没有树荫 530 米"]


def test_words_on_weak_contrast_are_bigger() -> None:
    sizes = [float(t.get("font-size")) for t in _group(items=ROAD, focus="没有树荫").iter("text")]
    assert sizes == [26, 32]


def test_short_pieces_are_labelled_below() -> None:
    group = _group(box=[72, 300, 1136, 150], items=[{"name": "甲", "value": 95}, {"name": "乙方", "value": 5, "label": "5 天"}], focus="乙方")
    inside, below = group.iter("text")
    assert float(inside.get("y")) < 402 < float(below.get("y")) <= 450


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"items": ROAD[:1]}, "2–6"),
        ({"items": [ROAD[0], {"name": "x", "value": 0}]}, "大于 0"),
        ({"items": ROAD, "focus": "x"}, "不在 items"),
        ({"items": ROAD, "box": [72, 300, 1136, 60]}, "84px"),
        ({"items": [{"name": "a", "value": 999}, {"name": "b", "value": 1}]}, "太短"),
        ({"items": [{"name": "很长的主要部分", "value": 90}, {"name": "第一小段文字", "value": 5}, {"name": "第二小段文字", "value": 5}], "box": [72, 300, 900, 150]}, "挤在一起"),
        ({"share": 0.9}, "share"),
        ({"points": [[0, 0], [1, 1]]}, "3–12"),
    ],
)
def test_impossible_cuts_are_explained(raw: dict, message: str) -> None:
    with pytest.raises(texture_kit.TextureError, match=message):
        _group(**raw)


def test_bars_are_cut_only_along_their_long_sides() -> None:
    theme = chart_kit.build_theme(STYLE)
    assert theme.texture == "scissor" and theme.accent == "#1B2742" and theme.context == "#F7B731"
    for ring in _rings(texture_kit.bar_texture("scissor", (100, 100, 400, 40), "a")):
        assert all(min(y - 100, 140 - y) <= 3 for _, y in ring)


# ---------------------------------------------------------------- contrast on cut paper


@pytest.mark.parametrize(
    ("shape", "found"),
    [
        ('<path d="M100 100L600 104L596 400L98 396Z" fill="#1F6A4B"/>', []),
        ('<path d="M100 100L600 104L596 400L98 396Z" fill="#F7B731"/>', ["#F7B731"]),
        ('<path d="M100 100L600 104L596 400L98 396ZM180 180L400 180L400 260L180 260Z" fill="#1F6A4B" fill-rule="evenodd"/>', ["#FBF1DE"]),
        ('<path d="M100 100L600 104L98 160Z" fill="#1F6A4B"/>', ["#FBF1DE"]),  # inside the box, outside the triangle
        ('<path d="M100 100C300 50 500 50 600 100L600 400L100 400Z" fill="#1F6A4B"/>', ["#FBF1DE"]),  # curves are not judged
        ('<path d="M100 100L600 104L596 400L98 396Z" fill="#1F6A4B" fill-opacity="0.12"/>', ["#FBF1DE"]),  # neither are tints
    ],
)
def test_text_is_judged_against_the_paper_it_stands_on(shape: str, found: list[str]) -> None:
    root = ET.fromstring(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720"><rect width="1280" height="720" fill="#FBF1DE" data-pptx-role="background"/>'
        f'{shape}<text x="200" y="220" font-size="26" fill="#FBF1DE">树荫</text></svg>'
    )
    findings: list = []
    deck_lint._check_svg_contrast(root, "01", None, findings)
    assert [f.details["background"] for f in findings] == found


# ---------------------------------------------------------------- recommendation


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


def test_recommended_for_schools_and_neighbourhoods() -> None:
    assert _rank(purpose="keynote", topic="枫林小学步行路线调查：上学路上缺一片树荫", tone_text="温暖")[0] == "papercut"
    assert "papercut" in _rank(purpose="keynote", topic="社区公益项目", tone_text="温暖")[:3]


def test_not_recommended_for_pitches_or_boards() -> None:
    assert "papercut" not in _rank(purpose="pitch", topic="A 轮融资", tone_text="数据")[:4]
    assert "papercut" not in _rank(purpose="exec-report", topic="董事会季度复盘", data_density=80)[:5]
