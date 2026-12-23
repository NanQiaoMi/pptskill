"""M14 PR N5: the clear manual style: one real object, taken apart, with orange only on the part to act on."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import chart_kit
import deck_lint
import iso_kit
import pytest
import style_recommend
import style_registry
import texture_kit
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/clear-manual"
STYLE = style_registry.read_preset("clear-manual")
ORANGE = {"#F2581B", "#FF8A55", "#C4400C"}
ORDER = {
    "cover-hero": "cover", "section-break": "section", "statement": "content", "big-kpi": "content",
    "data-spotlight": "content", "two-column-compare": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"
TABLE = [
    {"name": "top", "at": [0, 0, 40], "size": [60, 40, 4], "move": [0, 0, 20], "label": "桌面"},
    *({"name": f"leg{i}", "at": [x, y, 0], "size": [4, 4, 40]} for i, (x, y) in enumerate([(0, 0), (56, 0), (0, 36), (56, 36)])),
]
TABLE[4]["label"] = "桌腿 ×4"
LINES = [{"name": "座面", "value": 6, "repeat": 5}, {"name": "后腿", "value": 40}]


def _group(style: dict = STYLE, **raw) -> ET.Element:
    return ET.fromstring(texture_kit.render({"box": [84, 180, 800, 440], **raw}, style))


def _points(d: str) -> list[tuple[float, float]]:
    return [(float(a), float(b)) for a, b in re.findall(r"(-?[\d.]+) (-?[\d.]+)", d)]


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


def test_every_page_has_orange_but_no_orange_sentences() -> None:
    for page in PAGES.glob("*.svg"):
        root = ET.parse(page).getroot()
        assert ORANGE & {e.get(k) for e in root.iter() for k in ("fill", "stroke")}, page.stem
        words = [t.text for t in root.iter(f"{SVG}text") if t.get("fill") in ORANGE]
        assert all(re.fullmatch(r"\d+|座面 ×1", w) for w in words), page.stem


def test_steps_are_numbered_in_order() -> None:
    root = ET.parse(PAGES / "process-flow.svg").getroot()
    groups = [g for g in root.findall(f"{SVG}g") if g.get("id").startswith("step-")]
    assert [next(t.text for t in g.iter(f"{SVG}text")) for g in groups] == ["1", "2", "3", "4"]


def test_exemplar_deck_has_no_findings(tmp_path: Path) -> None:
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "style.json").write_text(json.dumps(STYLE, ensure_ascii=False), "utf-8")
    slides = []
    for number, (name, role) in enumerate(ORDER.items(), 1):
        slide = f"{number:02d}_{name}"
        shutil.copy(PAGES / f"{name}.svg", tmp_path / "svg_output" / f"{slide}.svg")
        root = ET.parse(PAGES / f"{name}.svg").getroot()
        ids = [g.get("id") for g in root.findall(f"{SVG}g") if g.get("id") != "footer"]
        slides.append({
            "id": slide, "role": role, "archetype": name, "message": name, "content": {}, "hierarchy": ids, "images": [],
            "density": "anchor" if role != "content" else "breathing",
            "motion": {"units": [{"id": i, "role": "hero" if not n else "secondary"} for n, i in enumerate(ids)], "transition": "default"},
        })
    board = {"deck": "clear-manual", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- blocks


def test_nearer_blocks_are_painted_later() -> None:
    order = iso_kit.paint_order({"front": (0, 10, 0, 5, 5, 5), "lid": (0, 0, 9, 20, 20, 1), "floor": (0, 0, -1, 20, 20, 1), "back": (0, 0, 0, 5, 5, 5)})
    assert order.index("floor") < order.index("back") < order.index("front") < order.index("lid")


def test_merging_keeps_the_order_of_overlapping_faces() -> None:
    blocks = {p["name"]: (*map(float, p["at"]), *map(float, p["size"])) for p in TABLE}
    stack = iso_kit.picture(blocks, ("top", "right", "left"), scale=3)
    merged = [(style, face) for style, faces in iso_kit.merge(stack) for face in faces]
    assert sorted(map(str, merged)) == sorted(map(str, stack)) and len(iso_kit.merge(stack)) < len(stack) / 2
    place = {str(item): n for n, item in enumerate(merged)}
    for n, low in enumerate(stack):
        for high in stack[n + 1:]:
            if iso_kit._cover(low[1], high[1]):
                assert place[str(low)] < place[str(high)]


def test_leader_lines_never_cross() -> None:
    anchors = [(300, 200), (120, 210), (260, 205), (90, 400), (310, 398)]
    lines = iso_kit.leaders(anchors, 600, 180, 460, 44)
    assert lines and [line[0] for line in lines] == anchors
    assert not any(iso_kit.crossing(a, b) for n, a in enumerate(lines) for b in lines[n + 1:])
    rows = sorted(line[-1][1] for line in lines)
    assert all(b - a >= 44 - 1e-6 for a, b in zip(rows, rows[1:])) and 180 <= rows[0] and rows[-1] <= 460
    assert iso_kit.leaders(anchors, 600, 180, 300, 44) is None


@pytest.mark.parametrize("preset", style_registry.flagships())
def test_an_object_is_taken_apart_with_one_lit_part(preset: str) -> None:
    style = style_registry.read_preset(preset)
    group = _group(style, material="isometric", parts=TABLE, focus="top")
    fills = [p.get("fill") for p in group.iter("path") if p.get("fill") != "none"]
    assert style["palette"]["accent"].upper() in fills
    assert [t.text for t in group.iter("text")] == ["桌面", "桌腿 ×4"]
    assert any(p.get("stroke-dasharray") for p in group.iter("path"))
    for path in (p for p in group.iter("path") if "a" not in p.get("d")):  # arcs belong to the leader dots
        assert all(82 <= x <= 886 and 178 <= y <= 622 for x, y in _points(path.get("d")))


def test_dimension_lines_are_exact() -> None:
    group = _group(material="dimension", items=LINES, focus="座面", unit="年", mark=30)
    ink, orange = STYLE["palette"]["text"], STYLE["palette"]["accent"]
    ends = {}
    for path in group.iter("path"):
        if path.get("fill") == "none" and (path.get("stroke"), path.get("stroke-width")) in {(ink, "2"), (orange, "3")}:
            ends.setdefault(path.get("stroke"), sorted({float(x) for x in re.findall(r"M([\d.]+) [\d.]+V", path.get("d"))}))
    seat, leg = ends[orange], ends[ink]
    assert len(seat) == 6 and len(leg) == 2
    year = (leg[1] - leg[0]) / 40
    assert seat == pytest.approx([leg[0] + 6 * year * n for n in range(6)], abs=0.11)
    assert float(next(group.iter("line")).get("x1")) == pytest.approx(leg[0] + 30 * year, abs=0.11)
    assert [t.text for t in group.iter("text")] == ["座面", "后腿", "6", "6", "6", "6", "6", "40", "0", "10 年", "20 年", "30 年", "40 年"]


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"material": "isometric"}, "layers"),
        ({"material": "isometric", "parts": []}, "1–40"),
        ({"material": "isometric", "parts": [{"name": "a", "at": [0, 0, 0], "size": [1, 0, 1]}]}, "1–40"),
        ({"material": "isometric", "parts": [TABLE[0], TABLE[0]]}, "重复"),
        ({"material": "isometric", "parts": [TABLE[0], {"name": "x", "at": [5, 5, 41], "size": [4, 4, 9]}]}, "同一块地方"),
        ({"material": "isometric", "parts": TABLE, "focus": "chair"}, "不在 parts"),
        ({"material": "isometric", "parts": [{**p, "label": p["name"]} for p in TABLE], "box": [84, 180, 800, 120]}, "引线"),
        ({"material": "dimension", "items": LINES[:1]}, "2–7"),
        ({"material": "dimension", "items": LINES, "focus": "x"}, "不在 items"),
        ({"material": "dimension", "items": LINES, "mark": 400}, "mark"),
        ({"material": "dimension", "items": LINES, "box": [84, 180, 260, 440]}, "太短"),
        ({"material": "dimension", "items": LINES, "box": [84, 180, 800, 120]}, "放不下"),
    ],
)
def test_impossible_drawings_are_explained(raw: dict, message: str) -> None:
    with pytest.raises(texture_kit.TextureError, match=message):
        _group(**raw)


def test_charts_put_orange_on_the_focus_only() -> None:
    theme = chart_kit.build_theme(STYLE)
    assert theme.context == "#B7CBD6" and not theme.texture
    assert chart_kit.contrast(theme.accent, theme.bg) >= 4.8 > chart_kit.contrast(STYLE["palette"]["accent"], theme.bg)


@pytest.mark.parametrize(("color", "bg"), [("#F2581B", "#F2F6F7"), ("#F2581B", "#FFFFFF"), ("#334455", "#0B0B0F"), ("#12324A", "#F2F6F7")])
def test_readable_moves_a_colour_no_further_than_needed(color: str, bg: str) -> None:
    found = chart_kit.readable(color, bg)
    assert chart_kit.contrast(found, bg) >= 4.5
    if chart_kit.contrast(color, bg) >= 4.5:
        assert found == color
    else:
        assert chart_kit.contrast(found, bg) < 5


# ---------------------------------------------------------------- recommendation


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


def test_recommended_for_training_and_manuals() -> None:
    assert _rank(purpose="training", topic="如何安全地发布一次线上变更", tone_text="耐心、步骤清楚、可操作")[0] == "clear-manual"
    assert _rank(purpose="training", topic="咖啡机安装与保养")[0] == "clear-manual"


def test_not_recommended_for_stage_or_culture() -> None:
    assert "clear-manual" not in _rank(purpose="keynote", topic="新品发布会", tone_text="震撼、舞台感")[:3]
    assert "clear-manual" not in _rank(purpose="keynote", topic="竹纸手艺与非遗")[:3]
