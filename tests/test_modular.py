"""M18: the modular style: one large grid, three shapes, one cell for one share."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import grid_shapes as gs
import pytest
import style_recommend
import style_registry
import style_samples
import texture_kit
from page_visuals import text_width
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/modular"
STYLE = style_registry.read_preset("modular")
PLUM, PINK, CREAM, ORANGE = "#4A0F2E", "#F58FB0", "#FFF1DC", "#FF6B1A"
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render({"box": [64, 160, 1152, 440], **raw}, STYLE))


def _drawn(group: ET.Element) -> dict[str, int]:
    """Blocks of each colour, counted from the finished drawing."""
    page = f'<svg xmlns="http://www.w3.org/2000/svg"><g id="x">{"".join(ET.tostring(p, encoding="unicode") for p in group.iter("path"))}</g></svg>'
    return gs.tally(page).get("x", {})


def _page(name: str) -> dict[str, dict[str, int]]:
    return gs.tally((PAGES / f"{name}.svg").read_text("utf-8"))


def _total(name: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for fills in _page(name).values():
        for fill, count in fills.items():
            out[fill] = out.get(fill, 0) + count
    return out


# ---------------------------------------------------------------- shapes


def test_a_picture_is_read_cell_by_cell() -> None:
    blocks = gs.read(["◜◝·", "■■◤"], ["ab·", "aaf"])
    assert [(b.col, b.row, b.kind, b.mark) for b in blocks] == [
        (0, 0, "quarter", "a"), (1, 0, "quarter", "b"), (0, 1, "square", "a"), (1, 1, "square", "a"), (2, 1, "triangle", "f")]
    assert gs.size(blocks) == (3, 2)


def test_every_shape_stays_in_its_cell_and_leaves_the_gap() -> None:
    for glyph in "■" + gs.QUARTERS + gs.TRIANGLES:
        numbers = gs.outline(gs.Block(1, 1, glyph), 0, 0, 100, 3)
        points = [tuple(map(float, p)) for p in re.findall(r"(?:[ML]|1 )(-?[\d.]+) (-?[\d.]+)", numbers)]
        assert points and all(103 <= v <= 197 for p in points for v in p), glyph
    assert gs.outline(gs.Block(0, 0, "◤"), 0, 0, 100, 0) == "M0 0L100 0L0 100Z"  # the right angle sits where the name says
    assert gs.outline(gs.Block(0, 0, "◢"), 0, 0, 100, 0) == "M100 100L0 100L100 0Z"


def test_the_edge_of_the_page_cuts_only_squares() -> None:
    assert gs.outline(gs.Block(0, 0), -72, 0, 144).startswith("M0 ")
    with pytest.raises(gs.GridError, match="页边"):
        gs.outline(gs.Block(0, 0, "◜"), -72, 0, 144)
    with pytest.raises(gs.GridError):
        gs.outline(gs.Block(20, 0), 0, 0, 144)


@pytest.mark.parametrize("rows, marks", [([], None), (["··"], None), (["●"], None), (["■■"], ["a"]), (["■"], ["z"])])
def test_unreadable_pictures_are_explained(rows: list[str], marks: list[str] | None) -> None:
    with pytest.raises(gs.GridError) as error:
        gs.read(rows, marks)
    assert re.search(r"[\u4e00-\u9fff]", str(error.value))


def test_taking_blocks_apart_changes_nothing_but_their_places() -> None:
    blocks = gs.read(["◜◝·■", "■■◤■", "◟■◣◢"], ["ab·a", "aafa", "bbaa"])
    loose = gs.loosen(blocks, 8, 4)
    assert gs.inventory(loose) == gs.inventory(blocks)
    spots = {(b.col, b.row) for b in loose}
    assert len(spots) == len(blocks) and not any((c + 1, r) in spots or (c, r + 1) in spots for c, r in spots)
    with pytest.raises(gs.GridError):
        gs.loosen(blocks, 3, 3)


# ---------------------------------------------------------------- one cell is one share


def test_cells_never_round_in_silence() -> None:
    assert gs.cells_for(11000, 200) == 55 and gs.cells_for(1.8, 0.1) == 18 and gs.cells_for(3, 0.1) == 30
    with pytest.raises(gs.GridError, match="about"):
        gs.cells_for(5430, 200)
    assert gs.cells_for(5430, 200, about=True) == 27
    for value, per in ((-1, 1), (True, 1), (float("nan"), 1), (4, 0), ("4", 1)):
        with pytest.raises(gs.GridError):
            gs.cells_for(value, per)  # type: ignore[arg-type]
    with pytest.raises(gs.GridError, match="一格都不到"):
        gs.cells_for(10, 200, about=True)


@pytest.mark.parametrize("values, per", [([11000, 5400], 200), ([7, 12, 4], 1), ([1], 1), ([46, 10], 1)])
def test_piles_have_as_many_cells_as_their_values(values: list[int], per: int) -> None:
    items = [{"name": f"第{i}堆", "value": v} for i, v in enumerate(values)]
    group = _render(material="tiles", per=per, unit="人", focus="第0堆", items=items)
    assert _drawn(group) == {k: v for k, v in {ORANGE: values[0] // per, PINK: sum(values[1:]) // per}.items() if v}
    texts = ["".join(t.itertext()) for t in group.iter("text")]
    assert f"一格 = {per:,} 人" in texts and all(f"{v:,}" in texts for v in values)


def test_missing_cells_are_drawn_and_rounding_is_written_down() -> None:
    assert _drawn(_render(material="tiles", per=0.1, items=[{"value": 1.8, "of": 3}])) == {PINK: 18, "#742C50": 12}
    group = _render(material="tiles", per=200, about=True, items=[{"value": 5430}])
    assert any("四舍五入" in "".join(t.itertext()) for t in group.iter("text"))


@pytest.mark.parametrize("raw", [
    {"items": []}, {"items": [{"value": 1}] * 7}, {"items": [{"value": 0}]}, {"items": [{"value": 5}], "per": 2},
    {"items": [{"value": 5, "of": 4}]}, {"items": [{"value": 5}], "focus": "没有"}, {"items": [{"value": 9000}]},
    {"items": [{"name": "甲", "value": 5}], "focus": "甲", "on": "pink"}, {"items": [{"value": 5}], "on": "blue"},
    {"items": [{"value": 5}], "per": 2, "about": True, "legend": False},
    {"material": "assemble", "rows": ["■■"], "count": 3}, {"material": "assemble", "rows": ["■"], "marks": ["f"], "on": "cream"},
    {"material": "assemble", "rows": []}, {"material": "assemble", "rows": ["■·"], "eye": [1, 0]},
])
def test_impossible_drawings_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError) as error:
        _render(**{"material": "tiles", **raw})
    assert re.search(r"[\u4e00-\u9fff]", str(error.value))


def test_the_same_blocks_together_and_apart() -> None:
    raw = texture_kit.SPECIMENS["assemble"][1]
    together, apart = _render(material="assemble", **{**raw, "eye": None}), _render(material="assemble", **{**raw, "loose": True})
    assert _drawn(together) == _drawn(apart) == {PINK: 13, CREAM: 8, ORANGE: 1}


# ---------------------------------------------------------------- exemplars


def test_exemplars_are_complete_flat_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    grounds = []
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = ET.parse(PAGES / f"{name}.svg").getroot()
        shapes = [e for e in root.iter() if e.tag.removeprefix(SVG) in {"path", "rect"}]
        ground = root.find(f"{SVG}rect").get("fill")  # type: ignore[union-attr]
        grounds.append(ground)
        assert len(shapes) <= 60 and not any(e.get("filter") or e.get("opacity") or e.get("stroke") for e in root.iter()), name
        assert {e.get("fill") for e in shapes} <= {PLUM, PINK, CREAM, ORANGE}, name
        if ground != PLUM:
            assert ORANGE not in {e.get("fill") for e in root.iter()}, name
        for text in root.iter(f"{SVG}text"):
            assert text.get("fill") != ORANGE and float(text.get("font-size")) >= (28 if text.get("font-weight") != "500" else 20), name
    assert sum(g != PLUM for g in grounds) >= 2


def test_one_set_of_blocks_makes_the_bird_the_number_and_the_faces() -> None:
    people = {PINK: 13, CREAM: 8, ORANGE: 1}
    assert _total("cover-hero") == _total("big-kpi") == _total("two-column-compare") == people
    assert _total("data-spotlight") == {PINK: 21, ORANGE: 1}
    words = "".join((PAGES / "two-column-compare.svg").read_text("utf-8"))
    assert ">13<" in words and ">9<" in words


def test_words_on_blocks_are_one_text_box_on_the_grid() -> None:
    root = ET.parse(PAGES / "cover-hero.svg").getroot()
    title = next(t for t in root.iter(f"{SVG}text") if t.text == "一人一块")
    size, space = float(title.get("font-size")), float(title.get("letter-spacing"))
    assert size + space == 144 and float(title.get("x")) == -8 + 144 + space / 2


def test_exemplar_deck_has_no_findings(tmp_path: Path) -> None:
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "style.json").write_text(json.dumps(STYLE, ensure_ascii=False), "utf-8")
    slides = []
    for number, (name, role) in enumerate(ORDER.items(), 1):
        slide = f"{number:02d}_{name}"
        shutil.copy(PAGES / f"{name}.svg", tmp_path / "svg_output" / f"{slide}.svg")
        ids = [g.get("id") for g in ET.parse(PAGES / f"{name}.svg").getroot().findall(f"{SVG}g") if g.get("data-pptx-role") is None]
        slides.append({
            "id": slide, "role": role, "archetype": name, "message": name, "content": {}, "hierarchy": ids, "images": [],
            "density": "anchor" if role != "content" else "breathing",
            "motion": {"units": [{"id": i, "role": "hero" if not n else "secondary"} for n, i in enumerate(ids)], "transition": "default"},
        })
    board = {"deck": "modular", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []
    assert gs.main(["count", str(tmp_path)]) == 0


def test_count_says_when_there_is_nothing_to_count(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert gs.main(["count", str(tmp_path)]) == 2 and "没有页面" in capsys.readouterr().err


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一人一块", "声屿 Aria", "急诊分诊", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help Early"])
def test_cover_titles_are_whole_and_clear_of_the_figure(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_modular_cover(STYLE, sample))
    lines = [t for t in root.iter(f"{SVG}text") if "".join(t.itertext()) not in ("副题", "")]
    assert "".join("".join(t.itertext()) for t in lines).replace(" ", "") == title.replace(" ", "")
    for line in lines:
        size, space = float(line.get("font-size")), float(line.get("letter-spacing") or 0)
        rows = [part for part in (line.text, *(t.text for t in line)) if part and part.strip()]
        drops = sum(float(t.get("dy") or 0) for t in line)
        assert len(rows) <= 5 and float(line.get("y")) - size * 0.8 >= 40 and float(line.get("y")) + drops <= 664
        for words in rows:  # the figure starts at the seventh column
            assert float(line.get("x")) + text_width(words, size, bold=True) + space * (len(words) - 1) < 860, words


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("facts", [
    {"purpose": "tech-talk", "topic": "组件库与设计系统上线"}, {"purpose": "keynote", "topic": "团队协作与共建"}, {"purpose": "product-launch", "topic": "品牌升级与视觉识别"}])
def test_recommended_for_things_built_together(facts: dict) -> None:
    assert "modular" in _rank(**facts)[:2]


def test_not_recommended_for_boards_or_lyrical_topics() -> None:
    assert "modular" not in _rank(purpose="exec-report", topic="董事会季度复盘", data_density=80)[:5]
    assert "modular" not in _rank(purpose="exec-report", topic="合规审计报告")[:5]
    assert "modular" not in _rank(purpose="keynote", topic="诗歌与古镇文化", tone_text="克制 留白")[:5]


def test_neighbours_keep_their_topics() -> None:
    assert _rank(purpose="case-study", topic="跨部门审批流程优化")[0] == "metro"
    assert _rank(purpose="training", topic="设备安装操作指南", tone_text="步骤清楚")[0] == "clear-manual"


def test_meeting_notes_still_go_to_the_quiet_style() -> None:
    ranking = [s.preset for s in style_recommend.recommend_for_deck(ROOT / "evals/m14/stitch/meeting-notes")]
    assert ranking[0] == "swiss-data" and "modular" not in ranking[:3]


# ---------------------------------------------------------------- the meeting notes


def test_the_meeting_notes_count_what_they_say() -> None:
    pages = {p.stem: gs.tally(p.read_text("utf-8")) for p in sorted((ROOT / "evals/m14/modular/meeting-notes/svg_output").glob("*.svg"))}
    assert len(pages) == 7
    assert pages["02_dau"]["wall-diagram"] == {PLUM: 91}  # a hundred without nine
    assert pages["03_cause"]["people-diagram"] == {PINK: 11000 // 200, CREAM: 5400 // 200}
    assert pages["04_paid"]["rate-diagram"] == {PLUM: 18, PINK: 12}  # 1.8 of 3, a tenth of a point each
    assert pages["06_sync"]["calls-diagram"] == {PINK: 10, CREAM: 46}
