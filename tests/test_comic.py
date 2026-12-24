"""M16: the comic style: a panel is as large as its value, and one thing may break out of its frame."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import pytest
import style_recommend
import style_registry
import style_samples
import texture_kit
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/comic"
STYLE = style_registry.read_preset("comic")
INK, PAPER, HOT = "#111114", "#FFFCF2", "#E0006B"
ORDER = {
    "cover-hero": "cover", "section-break": "section", "statement": "content", "big-kpi": "content",
    "data-spotlight": "content", "two-column-compare": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"
Corners = list[tuple[float, float]]


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render(raw, STYLE))


def _page(name: str) -> ET.Element:
    return ET.parse(PAGES / f"{name}.svg").getroot()


def _group(name: str, group: str) -> ET.Element:
    return next(g for g in _page(name).iter(f"{SVG}g") if g.get("id") == group)


def _area(corners: Corners) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(corners, corners[1:] + corners[:1]))) / 2


def _frames(root: ET.Element, color: str | None = None, width: str = "7") -> list[Corners]:
    """Panels are the four-cornered shapes with the thick frame, in the order they were drawn."""
    found = []
    for e in root.iter():
        if e.tag.removeprefix(SVG) == "path" and e.get("stroke-width") == width and e.get("fill") != "none" and (color is None or e.get("fill") == color):
            for part in e.get("d").split("M")[1:]:
                numbers = [float(v) for v in re.findall(r"-?\d+\.?\d*", part)]
                if len(numbers) == 8:
                    found.append(list(zip(numbers[::2], numbers[1::2])))
    return found


def _ordered(panels: list[Corners]) -> list[Corners]:
    return sorted(panels, key=lambda p: (round(p[0][1]), p[0][0]))


# ---------------------------------------------------------------- exemplars


def test_exemplars_are_complete_flat_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = _page(name)
        assert len([e for e in root.iter() if e.tag.removeprefix(SVG) in {"path", "rect", "circle"}]) <= 60, name
        assert not any(e.get("filter") or e.get("opacity") or e.get("rx") for e in root.iter()), name
        assert not list(root.iter(f"{SVG}linearGradient")), name
        colors = {e.get(k) for e in root.iter() for k in ("fill", "stroke")} - {None, "none"}
        assert colors <= {INK, PAPER, HOT}, name


def test_exemplar_panels_match_their_numbers() -> None:
    seconds = _group("big-kpi", "seconds-diagram")
    assert [len(_frames(seconds, c, "6")) for c in (PAPER, INK, HOT)] == [6 + 4, 12, 18]
    areas = [_area(p) for p in _ordered(_frames(_group("data-spotlight", "panels-diagram")))]
    assert [round(a / sum(areas) * 40, 2) for a in areas] == [6, 12, 18, 4]
    heights = {}
    for side in ("before", "after"):
        heights[side] = [p[2][1] - p[0][1] for p in _ordered(_frames(_group("two-column-compare", f"{side}-diagram")))]
    assert [round(h / 11.8, 1) for h in heights["before"]] == [6, 12, 18, 4]
    assert [round(h / 11.8, 1) for h in heights["after"]] == [6, 12, 4, 4]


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
    board = {"deck": "comic", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- panels and the one that breaks out


@pytest.mark.parametrize("values,cuts,rows", [
    ([6, 12, 18, 4], [3], None), ([6, 12, 18, 4], [], [2, 2]), ([1, 1], [1], None), ([3.5, 8, 2.5], [2], [3]),
    ([30, 5, 5, 40, 10, 10], [], None), ([80, 20], [], None), ([2, 2, 2, 2, 2, 2, 2, 2], [1, 3], [4, 4])])
def test_the_area_of_a_panel_is_its_value(values: list[float], cuts: list[int], rows: list[int] | None) -> None:
    items = [{"name": "步", "value": v, "label": "", **({"cut": True} if i in cuts else {})} for i, v in enumerate(values)]
    root = _render(material="panels", box=[64, 150, 1152, 500], items=items, **({"rows": rows} if rows else {}))
    panels = _ordered(_frames(root))
    assert len(panels) == len(values)
    share = sum(map(_area, panels)) / sum(values)
    assert [_area(p) / share for p in panels] == pytest.approx(values, rel=0.004)
    for x, y in (corner for p in panels for corner in p):
        assert 63.9 <= x <= 1216.1 and 149.9 <= y <= 650.1
    assert sum(abs(p[0][0] - p[3][0]) > 1 for p in panels) == len(cuts)  # only the chosen gutters lean


def test_a_narrow_panel_moves_the_strip_to_more_rows() -> None:
    items = [{"name": n, "value": v} for n, v in (("点单", 6), ("做咖啡", 12), ("找是哪一杯", 18), ("拿走", 4))]
    wide = _ordered(_frames(_render(material="panels", box=[0, 100, 1280, 500], items=items, min_width=100)))
    tight = _ordered(_frames(_render(material="panels", box=[0, 100, 1280, 500], items=items, min_width=180)))
    assert len({round(p[0][1]) for p in wide}) == 1 and len({round(p[0][1]) for p in tight}) == 2
    assert min(p[1][0] - p[0][0] for p in tight) >= 180


def test_only_the_focus_is_coloured_and_the_scene_is_counted() -> None:
    items = [{"name": "等", "value": 10, "scene": "person", "count": 7}, {"name": "做", "value": 10, "dark": True}]
    root = _render(material="panels", box=[64, 150, 1152, 400], focus="等", items=items)
    assert [len(_frames(root, c)) for c in (HOT, INK, PAPER)] == [1, 1, 0]
    people = next(e.get("d") for e in root.iter("path") if e.get("fill") == INK and not e.get("stroke"))
    assert people.count("M") == 7 * 2  # a head and shoulders each
    assert [t.get("fill") for t in root.iter("text")] == [PAPER] * 4


@pytest.mark.parametrize("subject", sorted(texture_kit.PROPS))
@pytest.mark.parametrize("out", [0.08, 0.3])
def test_the_subject_breaks_out_by_as_much_as_it_says(subject: str, out: float) -> None:
    root = _render(material="burst", box=[40, 100, 1200, 500], subject=subject, out=out, lines=40)
    (panel,) = _frames(root)
    assert panel[0][1] == pytest.approx(100 + 3.5 + (500 - 26 - 7) * out, abs=0.1)
    lines = next(e.get("d") for e in root.iter("path") if e.get("fill") == INK and not e.get("stroke"))
    heights = [float(b) for _, b in re.findall(r"(-?\d+\.?\d*) (-?\d+\.?\d*)", lines)]
    assert min(heights) >= panel[0][1] - 0.1  # the speed lines stay inside


@pytest.mark.parametrize("raw", [
    {"material": "panels", "items": []}, {"material": "panels", "items": [{"value": 1}]}, {"material": "panels", "items": [{"value": 1}] * 9},
    {"material": "panels", "items": [{"value": 0}, {"value": 1}]}, {"material": "panels", "items": [{"value": True}, {"value": 1}]}, {"material": "panels", "items": [{"value": "3"}, {"value": 1}]},
    {"material": "panels", "items": [{"value": 1, "cut": True}, {"value": 1}]}, {"material": "panels", "rows": [3], "items": [{"value": 1}] * 2},
    {"material": "panels", "rows": [1, 1], "items": [{"value": 1}, {"value": 1, "cut": True}]}, {"material": "panels", "focus": "无", "items": [{"name": "有", "value": 1}] * 2},
    {"material": "panels", "items": [{"value": 1, "scene": "cat"}, {"value": 1}]}, {"material": "panels", "items": [{"value": 1, "scene": "cup", "count": 0}, {"value": 1}]},
    {"material": "panels", "items": [{"value": 1000}, {"value": 1}]}, {"material": "panels", "box": [0, 0, 300, 120], "items": [{"value": 1, "scene": "cup", "count": 40}, {"value": 1}]},
    {"material": "burst", "subject": "cat"}, {"material": "burst", "out": 0.9}, {"material": "burst", "fill": "red"}, {"material": "burst", "box": [0, 0, 200, 600]}])
def test_impossible_drawings_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match="[一-鿿]"):
        _render(**{"box": [40, 150, 1200, 450], **raw})


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["早高峰的四十秒", "声屿 Aria", "为什么咖啡做好了还没人拿走：一次服务流程复盘和三处改动", "Forty Seconds at the Morning Counter"])
def test_cover_titles_are_whole_and_stay_in_their_panel(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_comic_cover(STYLE, sample))
    head = next(g for g in root.iter(f"{SVG}g") if g.get("id") == "headline")
    lines = ["".join(t.itertext()) for t in head.iter(f"{SVG}text")]
    assert "".join(lines).replace(" ", "") == title.replace(" ", "")
    assert max(float(t.get("y")) for t in head.iter(f"{SVG}text")) < 440


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("facts", [
    {"purpose": "case-study", "topic": "门店服务改进"}, {"purpose": "keynote", "topic": "用户体验里的等待时间"},
    {"purpose": "training", "topic": "时间管理与提效"}, {"purpose": "case-study", "topic": "客服流程复盘"}])
def test_recommended_for_service_and_time(facts: dict) -> None:
    assert "comic" in _rank(**facts)[:2]


@pytest.mark.parametrize("facts", [
    {"purpose": "exec-report", "topic": "董事会季度复盘", "data_density": 80}, {"purpose": "exec-report", "topic": "服务改进 董事会季度复盘", "data_density": 80},
    {"purpose": "training", "topic": "合规培训"}, {"purpose": "keynote", "topic": "非遗手艺文化", "tone_text": "安静 留白"}])
def test_not_recommended_for_boards_compliance_or_culture(facts: dict) -> None:
    assert "comic" not in _rank(**facts)[:5]
