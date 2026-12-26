"""M22: the cutaway style: a room is as large as its number, and a lit window is one household."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import house_shapes as hs
import pytest
import style_recommend
import style_registry
import style_samples
import texture_kit
from chart_kit import contrast
from page_visuals import text_width
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REFERENCES = ROOT / "skill/deck-designer/references"
PAGES = REFERENCES / "exemplars/cutaway"
CASE = ROOT / "evals/m14/cutaway/training/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/cutaway.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"
USES = [{"name": n, "value": v, "scene": k} for n, v, k in (("空调", 42, "sofa"), ("热水", 23, "bath"), ("做饭", 17, "cook"), ("电视电脑", 10, "desk"), ("照明", 8, "cat"))]


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("values", [[42, 23, 17, 10, 8], [1, 1], [50, 3, 2], [9, 8, 7, 6, 5, 4, 3, 2]])
def test_rooms_are_as_large_as_their_values(values: list[float]) -> None:
    rooms = hs.plan(values, (628, 128, 586, 496))
    whole = sum(w * h for _, _, w, h in rooms)
    for value, (_, _, w, h) in zip(values, rooms):
        assert w * h / whole == pytest.approx(value / sum(values))
    assert min(x for x, *_ in rooms) == 628 and max(x + w for x, _, w, _ in rooms) == pytest.approx(1214)
    assert max(y + h for _, y, _, h in rooms) == pytest.approx(624)


def test_floors_can_be_fixed_and_walls_keep_their_width() -> None:
    rooms = hs.plan([42, 23, 17, 10, 8], (0, 0, 586, 496), 10, [1, 2, 2])
    assert [round(y) for _, y, _, _ in rooms] == [0, 208, 208, 410, 410]
    assert rooms[2][0] - rooms[1][0] - rooms[1][2] == pytest.approx(10)


@pytest.mark.parametrize("call", [
    lambda: hs.plan([1], (0, 0, 500, 400)), lambda: hs.plan([1] * 9, (0, 0, 500, 400)), lambda: hs.plan([3, 0], (0, 0, 500, 400)),
    lambda: hs.plan([3, 2], (0, 0, 500, 400), 10, [1, 2]), lambda: hs.plan([3, 2], (0, 0, 8, 8)),
    lambda: hs.grid(0, (0, 0, 500, 400), 3), lambda: hs.grid(61, (0, 0, 500, 400), 3), lambda: hs.furnish(hs.Scene(), "pool", 0, 0),
])
def test_impossible_houses_are_explained(call) -> None:
    with pytest.raises(hs.HouseError, match=r"[\u4e00-\u9fff]"):
        call()


@pytest.mark.parametrize("name", hs.SCENES)
def test_every_corner_stands_on_the_floor_inside_its_size(name: str) -> None:
    scene, (wide, tall, draw) = hs.Scene(), hs.SCENES[name]
    draw(scene)
    x, y, w, h = scene.bounds()
    assert -14 <= x and x + w <= wide + 6 and -tall <= y and -1 <= y + h <= 3


def test_same_colours_join_only_when_nothing_lies_between() -> None:
    scene = hs.Scene()
    for x, color in ((0, hs.RED), (40, hs.RED), (0, hs.BLUE)):
        scene.rect(x, 0, 30, 30, color)
    assert len(scene.paths()) == 2
    scene.rect(5, 5, 10, 10, hs.RED)  # lies on the blue one
    assert len(scene.paths()) == 3


# ---------------------------------------------------------------- materials


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [600, 40, 620, 600], **raw}, STYLE)


def test_rooms_material_is_measured_by_the_same_tool() -> None:
    svg = _render(material="rooms", items=USES, focus="空调", unit="%")
    found = hs.rooms(svg)
    assert [v for _, _, v, _ in found] == [42, 23, 17, 10, 8]
    whole = sum(a for _, a, _, _ in found)
    assert all(a / whole == pytest.approx(v / 100, abs=0.002) for _, a, v, _ in found)
    marks = [e for e in ET.fromstring(svg).iter("path") if e.get("data-value")]
    assert [m.get("fill") == hs.LIT for m in marks] == [True, False, False, False, False]
    texts = list(ET.fromstring(svg).iter("text"))
    sizes = [float(t.get("font-size")) for t in texts[::2]]
    assert sizes == sorted(sizes, reverse=True) and min(sizes) >= 26
    assert all(float(t.get("x")) >= 600 and float(t.get("x")) + text_width(t.text, float(t.get("font-size")), bold=True) <= 1220 for t in texts)


@pytest.mark.parametrize(("count", "lit"), [(12, 9), (12, 0), (7, 7), (60, 23)])
def test_as_many_lights_as_asked(count: int, lit: int) -> None:
    found = [on for _, _, _, on in hs.rooms(_render(material="households", count=count, lit=lit))]
    assert (len(found), sum(found)) == (count, lit)


def test_which_lights_are_on() -> None:
    found = [on for _, _, _, on in hs.rooms(_render(material="households", count=6, lit=2, which=[2, 5]))]
    assert [i for i, on in enumerate(found, 1) if on] == [2, 5]


@pytest.mark.parametrize("raw", [
    {"material": "rooms"}, {"material": "rooms", "items": USES[:1]}, {"material": "rooms", "items": USES, "focus": "电梯"}, {"material": "rooms", "items": [{**USES[0], "scene": "pool"}, USES[1]]},
    {"material": "rooms", "items": [{"name": "一", "value": 99}, {"name": "很长的名字写不下", "value": 1}]}, {"material": "rooms", "items": USES, "box": [0, 0, 100, 100]},
    {"material": "rooms", "items": USES, "shape": [1, 1]}, {"material": "rooms", "items": USES, "wall": "gold"},
    {"material": "households"}, {"material": "households", "count": 5, "lit": 6}, {"material": "households", "count": 61, "lit": 1}, {"material": "households", "count": 5, "lit": 1, "which": [6]},
    {"material": "households", "count": 60, "lit": 1, "box": [0, 0, 220, 200]},
])
def test_impossible_materials_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match=r"[\u4e00-\u9fff]"):
        _render(**raw)


def test_measuring_from_the_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert hs.main(["rooms", str(PAGES / "data-spotlight.svg"), str(PAGES / "two-column-compare.svg")]) == 0
    said = capsys.readouterr().out
    assert "5 间，面积和数值一致" in said and "12 户，亮着 9 户" in said and "12 户，亮着 4 户" in said
    wrong = tmp_path / "wrong.svg"
    wrong.write_text((PAGES / "data-spotlight.svg").read_text("utf-8").replace('data-value="42"', 'data-value="60"'), "utf-8")
    assert hs.main(["rooms", str(wrong)]) == 1


# ---------------------------------------------------------------- exemplars and the case


def test_exemplars_are_complete() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")


@pytest.mark.parametrize("page", [*PAGES.glob("*.svg"), *CASE.glob("*.svg")], ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_pages_are_flat_and_can_be_projected(page: Path) -> None:
    source = page.read_text("utf-8")
    root = ET.fromstring(source)
    assert len(source.encode()) <= 300_000
    assert sum(e.tag.removeprefix(SVG) in {"path", "rect", "circle"} for e in root.iter()) <= 200
    assert not any(e.tag.removeprefix(SVG) in {"filter", "image", "clipPath", "radialGradient", "linearGradient"} for e in root.iter())
    assert all(float(t.get("font-size")) >= 22 for t in root.iter(f"{SVG}text"))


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
    board = {"deck": "cutaway", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一栋老楼的用电账本", "声屿 Aria", "急诊分诊", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help Early"])
def test_cover_titles_are_whole_and_clear_of_the_house(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_cutaway_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) < 568 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_by_night_and_by_day() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], ground) >= 4.5 for c in ("text", "muted", "accent") for ground in (colors["bg"], colors["surface"]))
    assert all(contrast(hs.INK, ground) >= 7 for ground in (*hs.GROUNDS, *hs.WARM, "#E6EEE8", "#B9CFBF"))


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一栋老楼的用电账本", "小区物业的一年", "新办公室搬迁：谁坐哪", "合租公寓怎么分电费"])
def test_recommended_for_households(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "cutaway"


def test_does_not_push_others_aside() -> None:
    assert style_registry.flagships()[34] == "cutaway"
    for topic, first in (("社区市集活动", "riso-duotone"), ("一窑青花瓷", "porcelain"), ("森林与湿地的一年", "qinglv"), ("深夜书店的一盏灯", "paperlight"), ("预算构成与募资进度", "glass")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据库架构"}):
        assert "cutaway" not in _rank(**facts)[:5]
