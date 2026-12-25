"""M17: the hanzi style: one character is one person, and the words live in the room its strokes leave."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import glyph_shapes
import pytest
import style_recommend
import style_registry
import style_samples
import texture_kit
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/hanzi"
STYLE = style_registry.read_preset("hanzi")
LIME, INK, RED = "#D8EE3C", "#12130F", "#C3001F"
ORDER = {
    "cover-hero": "cover", "section-break": "section", "statement": "content", "big-kpi": "content",
    "data-spotlight": "content", "two-column-compare": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"
needs_fonts = pytest.mark.skipif(not (ROOT / ".fonts" / glyph_shapes.FONT).is_file(), reason="run scripts/fetch_fonts.sh first")


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render({"box": [40, 100, 1200, 560], **raw}, STYLE))


def _page(name: str) -> ET.Element:
    return ET.parse(PAGES / f"{name}.svg").getroot()


def _group(name: str, group: str) -> ET.Element:
    return next(g for g in _page(name).iter(f"{SVG}g") if g.get("id") == group)


def _people(root: ET.Element, color: str) -> int:
    """人 is written as two closed outlines, left and right, so two outlines are one person."""
    outlines = _outlines(root, color)
    assert outlines % 2 == 0
    return outlines // 2


def _outlines(root: ET.Element, color: str) -> int:
    return sum(e.get("d").count("M") for e in root.iter() if e.tag.removeprefix(SVG) == "path" and e.get("fill") == color)


# ---------------------------------------------------------------- exemplars


def test_exemplars_are_complete_flat_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = _page(name)
        shapes = [e for e in root.iter() if e.tag.removeprefix(SVG) in {"path", "rect", "circle"}]
        assert len(shapes) <= 60, name
        assert not any(e.get("filter") or e.get("opacity") or e.get("stroke") or e.get("transform") for e in root.iter()), name
        assert {e.get("fill") for e in [*shapes, *root.iter(f"{SVG}text")]} <= {LIME, INK, RED}, name
        for e in shapes:  # cut to the page before it is written
            numbers = [float(v) for v in re.findall(r"-?\d+\.?\d*", e.get("d") or "")]
            if e.get("d") and not re.search("[a-z]", e.get("d").replace("Z", "")):
                assert -0.6 <= min(numbers) and max(numbers) <= 1280.6, name


def test_exemplar_people_match_their_numbers() -> None:
    kpi = _group("big-kpi", "people-diagram")
    assert (_people(kpi, RED), _people(kpi, INK)) == (1, 63)
    data = _page("data-spotlight")
    assert (_people(data, RED), _people(data, INK)) == (3, 3 + 21 + 64 - 3)


def test_exemplar_deck_has_no_findings(tmp_path: Path) -> None:
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "style.json").write_text(json.dumps(STYLE, ensure_ascii=False), "utf-8")
    slides = []
    for number, (name, role) in enumerate(ORDER.items(), 1):
        slide = f"{number:02d}_{name}"
        shutil.copy(PAGES / f"{name}.svg", tmp_path / "svg_output" / f"{slide}.svg")
        ids = [g.get("id") for g in _page(name).findall(f"{SVG}g") if g.get("data-pptx-role") is None]
        slides.append({
            "id": slide, "role": role, "archetype": name, "message": name, "content": {}, "hierarchy": ids, "images": [],
            "density": "anchor" if role != "content" else "breathing",
            "motion": {"units": [{"id": i, "role": "hero" if not n else "secondary"} for n, i in enumerate(ids)], "transition": "default"},
        })
    board = {"deck": "hanzi", "canvas": "ppt169", "language": "zh-CN", "motion_language": "apple", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- counted characters


@needs_fonts
@pytest.mark.parametrize("value,shape,lit", [(7, "7", 0), (38, "38", 2), (64, "64", 1), (90, "90", 0), (365, "365", 5), (1200, "1200", 0), (1200, "众", 1), (150, "林", 0)])
def test_the_shape_holds_exactly_as_many_characters_as_the_value(value: int, shape: str, lit: int) -> None:
    group = _render(material="glyph_count", char="人", value=value, shape=shape, lit=lit, legend=False)
    assert (_people(group, RED), _people(group, INK)) == (lit, value - lit)


@needs_fonts
@pytest.mark.parametrize("arrange", ["pile", "rows"])
def test_piles_are_exact_and_stand_on_one_line(arrange: str) -> None:
    items = [{"name": "甲", "value": 3, "label": "3", "lit": 1}, {"name": "乙", "value": 22, "label": "22"}, {"name": "丙", "value": 64, "label": "64"}]
    group = _render(material="glyph_count", char="人", arrange=arrange, items=items)
    assert (_people(group, RED), _people(group, INK)) == (1, 3 + 22 + 64 - 1)
    names = [t for t in group.iter("text") if t.text in {"甲", "乙", "丙"}]
    assert len({t.get("y") for t in names}) == 1


@needs_fonts
def test_one_character_for_many_is_said_in_the_legend() -> None:
    group = _render(material="glyph_count", char="人", value=12_000, each=100, unit="人", shape="人")
    assert _people(group, INK) == 120
    assert [t.text for t in group.iter("text")] == ["一个“人”＝100 人"]


@pytest.mark.parametrize("count", range(1, 80))
def test_layouts_never_lose_anyone(count: int) -> None:
    pile, block = glyph_shapes.pile_rows(count), glyph_shapes.block_rows(count, 10)
    assert sum(pile) == sum(block) == count
    assert max(block) <= 10 and min(pile) > 0


# ---------------------------------------------------------------- the giant character


@needs_fonts
@pytest.mark.parametrize("char,scale", [("大", 1.5), ("工", 1.4), ("人", 1.8), ("开", 1.5)])
def test_the_title_sits_in_empty_room(char: str, scale: float) -> None:
    box = (0, 0, 1280, 720)
    group = _render(material="glyph_giant", box=list(box), char=char, scale=scale, title=["停一下"], size=96)
    text = next(group.iter("text"))
    size, x, y = (float(text.get(k)) for k in ("font-size", "x", "y"))
    high = scale * 720
    wide = high * glyph_shapes.ratio(char)
    shape = glyph_shapes.place(glyph_shapes.strokes(char, 16), 640 - wide / 2, 360 - high / 2, high)
    for line in range(int(y - size * 0.8), int(y + size * 0.1), 4):
        assert not any(a < x + size * 1.5 and b > x - size * 1.5 for a, b in glyph_shapes._spans(shape, line)), line


@needs_fonts
def test_holes_stay_open_and_red_marks_one_stroke() -> None:
    assert sum(len(s) > 1 for s in glyph_shapes.strokes("O")) == 1
    group = _render(material="glyph_giant", char="寸", scale=1.2, lit=[2])
    assert _outlines(group, RED) == 1


@needs_fonts
def test_a_title_that_does_not_fit_is_refused_with_the_room_there_is() -> None:
    with pytest.raises(texture_kit.TextureError, match=r"放不下标题：最大一块是 \d+×\d+"):
        _render(material="glyph_giant", char="鑫", scale=1.6, title=["这是一句长得怎么也放不进去的标题"])


@needs_fonts
@pytest.mark.parametrize("raw", [
    {"material": "glyph_count", "value": 0}, {"material": "glyph_count", "value": 2.5}, {"material": "glyph_count", "value": True},
    {"material": "glyph_count", "value": 1250, "each": 100, "unit": "人"}, {"material": "glyph_count", "value": 1200, "each": 100}, {"material": "glyph_count", "value": 5000}, {"material": "glyph_count", "value": 1, "shape": "1"},
    {"material": "glyph_count", "value": 5, "lit": 6}, {"material": "glyph_count", "value": 5, "char": "人人"}, {"material": "glyph_count", "value": 5, "char": " "},
    {"material": "glyph_count", "items": []}, {"material": "glyph_count", "items": [{"value": 1}] * 7}, {"material": "glyph_count", "shape": "5", "items": [{"value": 5}]},
    {"material": "glyph_count", "value": 5, "arrange": "ring"}, {"material": "glyph_count", "value": 5, "arrange": "rows", "columns": 0},
    {"material": "glyph_giant", "char": ""}, {"material": "glyph_giant", "char": "工", "at": [0.5]}, {"material": "glyph_giant", "char": "工", "at": [9, 0]},
    {"material": "glyph_giant", "char": "工", "lit": [9]}, {"material": "glyph_giant", "char": "工", "title": [""]}, {"material": "glyph_giant", "char": "工", "room": "edge"}])
def test_impossible_drawings_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match="[一-鿿]"):
        _render(**raw)


@needs_fonts
def test_a_character_the_font_does_not_have_is_named() -> None:
    with pytest.raises(texture_kit.TextureError, match="没有“\U0002A6D6”这个字"):
        _render(material="glyph_giant", char="\U0002A6D6")


def test_a_missing_font_is_said_and_how_to_get_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(glyph_shapes, "FONT", "没有这个字体.ttf")
    glyph_shapes._font_path.cache_clear() if hasattr(glyph_shapes._font_path, "cache_clear") else None
    with pytest.raises(texture_kit.TextureError, match="fetch_fonts.sh"):
        _render(material="glyph_giant", char="工")


# ---------------------------------------------------------------- which character, samples and recommendation


@needs_fonts
@pytest.mark.parametrize("title,char", [("慢一点的工具", "工"), ("声屿 Aria", "声"), ("第三季度经营复盘", "度"), ("一次、两次、三次", "三"), ("Forty Seconds", "F"), ("的了和", ""), ("？！", "")])
def test_the_character_comes_from_the_title(title: str, char: str) -> None:
    found = glyph_shapes.choose(title)
    assert found == char or (char == "三" and found in "一两三次")


@needs_fonts
@pytest.mark.parametrize("title", ["慢一点的工具", "声屿 Aria", "新用户为什么总在第三关放弃，以及我们打算怎么把他们留下来", "Forty Seconds at the Morning Counter", "了不起的的的"])
def test_cover_titles_are_whole_and_clear_of_the_strokes(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="一句副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_hanzi_cover(STYLE, sample))
    groups = {g.get("id"): g for g in root.iter(f"{SVG}g")}
    said = "".join("".join(t.itertext()) for t in groups["headline"].iter(f"{SVG}text"))
    assert re.sub(r"\s", "", said) == re.sub(r"\s", "", title)
    assert "一句副题" in "".join(groups["subtitle"].itertext())
    boxes = [[float(v) for v in groups[k].get("data-pptx-bounds").split()] for k in ("headline", "subtitle")]
    for x, y, w, h in boxes:
        assert x >= 40 and y >= 40 and x + w <= 1240 and y + h <= 700
    (ax, ay, aw, ah), (bx, by, bw, bh) = boxes
    assert ax + aw <= bx or bx + bw <= ax or ay + ah <= by or by + bh <= ay


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("facts", [
    {"purpose": "community", "topic": "青湖夜跑团招募"}, {"purpose": "keynote", "topic": "我们的团队文化"},
    {"purpose": "training", "topic": "新人入职"}, {"purpose": "keynote", "topic": "汉字与中文写作"}])
def test_recommended_for_people_and_characters(facts: dict) -> None:
    assert "hanzi" in _rank(**facts)[:2]


@pytest.mark.parametrize("facts", [
    {"purpose": "exec-report", "topic": "董事会季度复盘", "data_density": 80}, {"purpose": "exec-report", "topic": "团队文化 董事会季度复盘", "data_density": 80},
    {"purpose": "training", "topic": "合规培训"}, {"purpose": "pitch", "topic": "融资路演"}, {"purpose": "training", "topic": "如何安装打印机"}])
def test_not_recommended_for_boards_compliance_or_manuals(facts: dict) -> None:
    assert "hanzi" not in _rank(**facts)[:5]
