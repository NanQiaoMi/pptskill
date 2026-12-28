"""M31: the gacha style: one capsule is one, what is in the globe is what is left, and the mix of colours is the share."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import gacha_shapes as ga
import deck_lint
import pytest
import style_recommend
import style_registry
import style_samples
import texture_kit
from chart_kit import contrast
from cyanotype_shapes import Print
from page_visuals import text_width
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REFERENCES = ROOT / "skill/deck-designer/references"
PAGES = REFERENCES / "exemplars/gacha"
CASE = ROOT / "evals/m14/gacha/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/gacha.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _shapes(paper: Print, *colors: str) -> list:
    return [q for color, shapes in paper.layers if not colors or color in colors for q in shapes]


def _bounds(shapes) -> tuple[float, float, float, float]:
    points = [p for q in shapes for p in q]
    return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [40, 40, 1200, 620], **raw}, STYLE)


def _items(*values: float) -> list[dict]:
    return [{"name": f"第{i}个", "value": v} for i, v in enumerate(values, 1)]


# ---------------------------------------------------------------- shapes


def _loose(spots, r: float, floor: float, walls) -> list:
    """The capsules that nothing holds up: each needs the floor, or something to its left and to its right."""
    out = []
    for i, (x, y) in enumerate(spots):
        if floor - r - y < 2:
            continue
        under = [b[0] - x for j, b in enumerate(spots) if j != i and b[1] > y - 1 and math.dist(b, (x, y)) - 2 * r < 2]
        under += walls(x, y)
        if not under or min(under) > 1e-3 or max(under) < -1e-3:
            out.append((x, y))
    return out


@pytest.mark.parametrize("first", range(1, 101, 20))
def test_any_number_of_capsules_comes_to_rest_in_the_globe(first: int) -> None:
    for count in range(first, first + 20):
        r, spots = ga.globe_spots(900, 260, 200, 412, count)
        assert len(spots) == count
        assert all(math.dist(a, b) >= 2 * r for i, a in enumerate(spots) for b in spots[:i])
        assert all(math.dist(p, (900, 260)) + r <= 200 and p[1] + r <= 412 for p in spots)
        assert _loose(spots, r, 412, lambda x, y: [x - 900] if 200 - r - math.dist((x, y), (900, 260)) < 2 and y > 259 else []) == []


@pytest.mark.parametrize("way", [0, 3])
def test_any_number_of_capsules_comes_to_rest_in_a_straight_jar(way: int) -> None:
    for count in range(1, 101):
        r, spots = ga.bin_spots((50, 80, 300, 400), count, way=way)
        assert len(spots) == count
        assert all(math.dist(a, b) >= 2 * r for i, a in enumerate(spots) for b in spots[:i])
        assert all(50 <= x - r and x + r <= 350 and 80 <= y - r and y + r <= 480 for x, y in spots)
        assert _loose(spots, r, 480, lambda x, y: ([-1] if x - r - 50 < 2 else []) + ([1] if 350 - x - r < 2 else [])) == []


def test_the_same_heap_comes_out_every_time() -> None:
    first = ga.globe_spots(0, 0, 200, 152, 77)
    ga._in_globe.cache_clear()
    assert ga.globe_spots(0, 0, 200, 152, 77) == first
    assert ga.shuffle(((ga.YELLOW, 9), (ga.PINK, 6)), 4) == ga.shuffle(((ga.YELLOW, 9), (ga.PINK, 6)), 4)


@pytest.mark.parametrize("groups", [((ga.YELLOW, 9), (ga.PINK, 6), (ga.BLUE, 4)), ((ga.YELLOW, 45), (ga.PINK, 30), (ga.BLUE, 20), (ga.ACCENT, 5)), ((ga.PINK, 1),)])
def test_the_mix_of_colours_is_the_share(groups) -> None:
    paper = Print()
    r, spots = ga.globe(paper, 640, 340, 300, 568, groups)
    assert len(spots) == sum(n for _, n in groups)
    for color, n in groups:
        assert len(_shapes(paper, color)) == n


@pytest.mark.parametrize("values, each", [((9, 6, 4, 1), 1), ((11000, 5400), 200), ((12, 55, 30, 48, 20, 7), 1), ((0, 3), 1)])
def test_a_tube_holds_as_many_as_its_number(values: tuple[int, ...], each: int) -> None:
    paper, colors = Print(), [f"#4060{10 + i}" for i in range(len(values))]
    rims = ga.tubes(paper, values, (60, 100, 1100, 520), each=each, colors=colors)
    assert len(rims) == len(values)
    assert [len(_shapes(paper, color)) for color in colors] == [v // each for v in values]
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 59.9 and right <= 1160.1 and top >= 99.9 and bottom <= 620.1


def test_few_capsules_stand_one_on_another_so_height_is_the_number() -> None:
    paper = Print()
    ga.tubes(paper, (9, 3), (0, 0, 600, 500), colors=("#111111", "#222222"))
    high = [len({round(sum(v for _, v in q) / len(q)) for q in _shapes(paper, c)}) for c in ("#111111", "#222222")]
    assert high == [9, 3]


def test_an_opened_capsule_fits_through_the_chute() -> None:
    for page, k in (("cover-hero", 1.03),):
        source = (PAGES / f"{page}.svg").read_text("utf-8")
        rings = [[tuple(map(float, p.split())) for p in ring.split("L")] for d in re.findall(rf'<path d="([^"]+)" fill="{ga.ACCENT}"', source) for ring in re.findall(r"M([^MZ]+)Z", d)]
        assert rings and all(max(u for u, _ in q) - min(u for u, _ in q) <= 2 * ga.CHUTE * k for q in rings)


@pytest.mark.parametrize("count, r", [(1, 30), (36, 29), (100, 14)])
def test_spilled_capsules_never_lie_on_each_other(count: int, r: float) -> None:
    spots = ga.spill(count, (30, 240, 640, 460), r)
    assert len(spots) == count and all(math.dist(a, b) > 2 * r for i, a in enumerate(spots) for b in spots[:i])
    assert all(30 <= x - r and x + r <= 670 and 240 <= y - r and y + r <= 700 for x, y in spots)


@pytest.mark.parametrize("kind", ga.TOYS)
def test_every_toy_stands_on_its_line(kind: str) -> None:
    paper = Print()
    ga.toy(paper, kind, 0, 0, floor=None)
    left, top, right, bottom = _bounds(_shapes(paper))
    assert -56 <= left and right <= 88 and top >= -140 and -4.5 <= bottom <= 4.5


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 2), (6, 6)])
def test_every_step_is_lower_than_the_last(steps: int, focus: int | None) -> None:
    paper = Print()
    spots = ga.slide(paper, steps, (60, 60, 1160, 560), focus=focus)
    assert len(spots) == steps and all(a[0] < b[0] and a[1] < b[1] for a, b in zip(spots, spots[1:]))
    left, top, right, bottom = _bounds(_shapes(paper))
    assert left >= 59.9 and right <= 1220.1 and top >= 59.9 and bottom <= 620.1


@pytest.mark.parametrize("draw", [
    lambda p: ga.globe_spots(0, 0, 200, 150, 0), lambda p: ga.globe_spots(0, 0, 200, 150, 101), lambda p: ga.globe_spots(0, 0, 200, 150, True), lambda p: ga.globe_spots(0, 0, 200, 150, 90, 40), lambda p: ga.globe_spots(0, 0, 30, 20, 80),
    lambda p: ga.bin_spots((0, 0, 100, 100), 50, 20), lambda p: ga.bin_spots((0, 0, 20, 20), 100), lambda p: ga.shuffle(((ga.PINK, -1),)), lambda p: ga.shuffle(()), lambda p: ga.heap(p, [(0, 0)], [], 20),
    lambda p: ga.tubes(p, (1,), (0, 0, 800, 600)), lambda p: ga.tubes(p, (1, 2.5), (0, 0, 800, 600)), lambda p: ga.tubes(p, (0, 0), (0, 0, 800, 600)), lambda p: ga.tubes(p, (300, 2), (0, 0, 800, 600)), lambda p: ga.tubes(p, (1, 2), (0, 0, 80, 600)), lambda p: ga.tubes(p, (1, 2), (0, 0, 800, 600), each=0),
    lambda p: ga.tray(p, (0, 0, 100, 100), [ga.PINK] * 100, 10), lambda p: ga.tray(p, (0, 0, 100, 100), [], 10), lambda p: ga.spill(60, (0, 0, 200, 200), 30), lambda p: ga.spill(1, (0, 0, 20, 200), 30),
    lambda p: ga.slide(p, 1, (0, 0, 800, 500)), lambda p: ga.slide(p, 7, (0, 0, 800, 500)), lambda p: ga.slide(p, 3, (0, 0, 120, 500)), lambda p: ga.slide(p, 6, (0, 0, 1200, 120)), lambda p: ga.toy(p, "dragon", 0, 0),
])
def test_impossible_capsules_are_explained(draw) -> None:
    with pytest.raises(ga.GachaError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_the_jar_names_every_kind_and_marks_one() -> None:
    root = ET.fromstring(_render(material="capsulejar", focus=2, unit="颗", items=_items(12, 5)))
    words = {w.text: w.get("fill") for w in root.iter("text")}
    assert set(words) == {"第1个", "12颗", "第2个", "5颗"} and words["12颗"] != words["5颗"]


def test_tubes_name_every_number_and_mark_one() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="capsuletubes", focus=1, each=100, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "capsulejar"}, {"material": "capsulejar", "items": _items(3)}, {"material": "capsulejar", "items": _items(3, 2.5)}, {"material": "capsulejar", "items": _items(60, 50)}, {"material": "capsulejar", "items": _items(0, 0)}, {"material": "capsulejar", "items": _items(1, 2, 3, 4, 5)}, {"material": "capsulejar", "items": _items(3, 2), "box": [0, 0, 200, 200]}, {"material": "capsulejar", "items": [{"name": "一个特别特别特别特别特别特别特别特别长的名字", "value": 3}, {"name": "乙", "value": 2}], "box": [0, 0, 760, 400]},
    {"material": "capsuletubes"}, {"material": "capsuletubes", "items": _items(3)}, {"material": "capsuletubes", "items": _items(1, 200)}, {"material": "capsuletubes", "items": _items(2, 3), "focus": 3}, {"material": "capsuletubes", "items": _items(2, 3), "each": 0}, {"material": "capsuletubes", "items": _items(2, 3), "each": "两"}, {"material": "capsuletubes", "items": _items(12345678, 23456788), "each": 1234567}, {"material": "capsuletubes", "items": _items(2, 3), "box": [0, 0, 100, 100]},
    {"material": "capsuleslide"}, {"material": "capsuleslide", "items": ["甲"]}, {"material": "capsuleslide", "items": ["甲", ""]}, {"material": "capsuleslide", "items": ["甲", "乙"], "focus": 0}, {"material": "capsuleslide", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "capsuleslide", "items": ["甲", "乙"], "box": [0, 0, 500, 110]},
])
def test_impossible_materials_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match=r"[\u4e00-\u9fff]"):
        _render(**raw)


# ---------------------------------------------------------------- the pages say what they show


def _count(page: Path, group: str, color: str) -> int:
    root = ET.parse(page).getroot()
    part = next(g for g in root.iter(f"{SVG}g") if g.get("id") == group)
    return sum(len(re.findall("M", e.get("d"))) for e in part.iter(f"{SVG}path") if e.get("fill") == color)


@pytest.mark.parametrize("page, group, counts", [
    (PAGES / "data-spotlight.svg", "tubes-chart", (9, 6, 4, 1)), (PAGES / "big-kpi.svg", "tray-diagram", (45, 30, 20, 5)), (PAGES / "two-column-compare.svg", "jars-diagram", (36, 22, 17, 5)),
    (CASE / "02_drop.svg", "globe-diagram", (31, 30, 30, 9)), (CASE / "03_cause.svg", "jars-chart", (55, 0, 0, 27)), (CASE / "05_sync.svg", "spill-diagram", (10, 36, 0, 0)), (CASE / "04_price.svg", "capsules-diagram", (None, 1, 1, 1)),
])
def test_the_pages_show_as_many_as_they_say(page: Path, group: str, counts: tuple) -> None:
    drawn = [_count(page, group, color) for color in (ga.YELLOW, ga.PINK, ga.BLUE, ga.ACCENT)]
    # the rabbit wears a yellow scarf and has pink ears, a nose
    extra = [1, 3, 0, 0] if page.name == "data-spotlight.svg" else [0, 0, 0, 0]
    assert [d for d, n in zip(drawn, counts) if n is not None] == [n + e for n, e in zip(counts, extra) if n is not None]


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
    assert len(source.encode()) <= 480_000
    assert sum(e.tag.removeprefix(SVG) in {"path", "rect", "circle"} for e in root.iter()) <= 300
    assert not any(e.tag.removeprefix(SVG) in {"filter", "image", "clipPath", "radialGradient", "linearGradient"} for e in root.iter())
    assert all(float(t.get("font-size")) >= 22 for t in root.iter(f"{SVG}text"))


@pytest.mark.parametrize("page", [*PAGES.glob("*.svg"), *CASE.glob("*.svg")], ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_the_accent_stays_rare(page: Path) -> None:
    area = 0.0
    for e in ET.parse(page).getroot().iter(f"{SVG}path"):
        if e.get("fill") in {ga.ACCENT}:
            for ring in re.findall(r"M([^MZ]+)Z", e.get("d")):
                q = [tuple(map(float, p.split())) for p in ring.split("L")]
                area += abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2
    assert area <= 0.03 * 1280 * 720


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
    board = {"deck": "gacha", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_gacha_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 600 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(ga.INK, ga.FOAM) >= 7 and contrast(ga.ACCENT, ga.MINT) >= 4.5
    assert contrast(ga.CREAM, ga.NIGHT) >= 7 and contrast(ga.YELLOW, ga.NIGHT) >= 4.5
    assert contrast(ga.CREAM, ga.RED_DARK) >= 4.5 and contrast(ga.CREAM, ga.COUNTER_DARK) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["新一批扭蛋的抽样", "盲盒里到底装了什么", "一批零件怎么抽检", "一家玩具店的新年计划", "年会抽奖怎么办才公平", "What random sampling told a toy shop"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "gacha"


def test_does_not_push_others_aside() -> None:
    assert "gacha" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "gacha" not in _rank(**facts)[:5]
