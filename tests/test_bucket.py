"""M35: the bucket style: the water never stands higher than the shortest board."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import bucket_shapes as bk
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
PAGES = REFERENCES / "exemplars/bucket"
CASE = ROOT / "evals/m14/bucket/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/bucket.json").read_text("utf-8"))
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


@pytest.mark.parametrize("heights", [(.86, .95, .90, .55, .92, .97, .88), (.95, .55, .86, .92), (.9, .9, .3), (.4, .5, .6, .7, .8)])
@pytest.mark.parametrize("water", [None, .2, 1.0])
def test_the_water_stands_no_higher_than_the_shortest_board(heights: tuple[float, ...], water: float | None) -> None:
    paper = Print()
    level = bk.barrel(paper, 640, 640, 460, heights, tall=500, water=water, shade=None)
    low = min(heights)
    assert (640 - level) / 500 == pytest.approx(low if water is None else min(water, low))
    runs_out = water is None or water >= low
    assert bool(_shapes(paper, bk.POUR)) == runs_out
    x0, y0, x1, y1 = _bounds(_shapes(paper, bk.WATER))
    assert y0 >= level - 72 and x0 >= 640 - 230 and x1 <= 640 + 230


def test_a_mended_bucket_holds_its_water() -> None:
    paper = Print()
    bk.barrel(paper, 640, 640, 460, (.93, .95, .94, .96, .94), tall=500, short=4, pour=False)
    assert not _shapes(paper, bk.POUR) and _shapes(paper, bk.WATER) and _shapes(paper, bk.RED)
    dry = Print()
    bk.barrel(dry, 640, 640, 460, (.93, .95, .94), water=0)
    assert not _shapes(dry, bk.WATER, bk.POUR)


@pytest.mark.parametrize("values", [(92, 85, 78, 46), (11000, 5400), (3, 5, 2, 4, 3, 6, 1), (70, 64)])
def test_boards_are_as_high_as_the_numbers(values: tuple[float, ...]) -> None:
    paper = Print()
    spots = bk.boards(paper, values, (40, 100, 1200, 520), focus=len(values))
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 39 and x1 <= 1241 and y0 == pytest.approx(100, abs=0.1) and y1 <= 621
    assert [(610 - top) / 510 for _, top in spots] == pytest.approx([v / max(values) for v in values])
    a, b, c, d = _bounds(_shapes(paper, bk.RED))
    assert b == pytest.approx(spots[-1][1], abs=0.1) and d == pytest.approx(610, abs=0.1) and a < spots[-1][0] < c


@pytest.mark.parametrize("count, lit, across", [(24, 17, 6), (1, 0, None), (1, 1, None), (100, 100, None), (9, 4, None), (11, 10, 4)])
def test_as_many_buckets_are_full_as_it_says(count: int, lit: int, across: int | None, monkeypatch) -> None:
    paper = Print()
    spots = bk.pails(paper, count, lit, (100, 50, 800, 620), across=across)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 99 and x1 <= 901 and y0 >= 49 and y1 <= 671 and len(set(spots)) == count
    calls = []
    monkeypatch.setattr(bk, "pail", lambda paper, x, foot, wide, full=True: calls.append(full))
    bk.pails(Print(), count, lit, (100, 50, 800, 620), across=across)
    assert calls == [True] * lit + [False] * (count - lit)


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6), (5, 1), (2, 1)])
def test_the_board_and_the_water_rise_with_every_step(steps: int, focus: int | None, monkeypatch) -> None:
    paper = Print()
    spots = bk.mending(paper, steps, (60, 100, 1160, 420), focus=focus)
    assert [x for x, _ in spots] == pytest.approx([60 + 1160 / steps * (i + 0.5) for i in range(steps)])
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 59 and x1 <= 1221 and y0 >= 99 and y1 <= 521
    calls = []
    monkeypatch.setattr(bk, "barrel", lambda paper, x, foot, wide, heights, **k: calls.append((heights[2], k["water"], k["short"])))
    bk.mending(Print(), steps, (60, 100, 1160, 420), focus=focus)
    done = focus or steps
    shares = [share for share, *_ in calls[:done]]
    assert shares == sorted(set(shares)) and all(water is None and short == 3 for _, water, short in calls[:done])
    assert all(water == 0 and short is None for _, water, short in calls[done:])
    assert focus not in (None, steps) or shares[-1] == pytest.approx(.96)


def test_the_pages_count_what_they_say() -> None:
    page = ET.parse(CASE / "05_sync.svg").getroot()
    drops = {c: sum(len(re.findall("M", e.get("d"))) for e in page.iter(f"{SVG}path") if e.get("fill") == c) for c in (bk.RED, bk.FOAM)}
    assert drops == {bk.RED: 36, bk.FOAM: 10}


@pytest.mark.parametrize("draw", [
    lambda p: bk.boards(p, (1,), (0, 0, 800, 600)), lambda p: bk.boards(p, (0, 2), (0, 0, 800, 600)), lambda p: bk.boards(p, (1, 2), (0, 0, 60, 600)), lambda p: bk.boards(p, (1, 900), (0, 0, 800, 600)),
    lambda p: bk.mending(p, 1, (0, 0, 800, 300)), lambda p: bk.mending(p, 7, (0, 0, 800, 300)), lambda p: bk.mending(p, 3, (0, 0, 800, 40)), lambda p: bk.mending(p, 3, (0, 0, 800, 300), focus=4),
    lambda p: bk.pails(p, 0, 0, (0, 0, 800, 600)), lambda p: bk.pails(p, 101, 5, (0, 0, 800, 600)), lambda p: bk.pails(p, 5, 6, (0, 0, 800, 600)), lambda p: bk.pails(p, 60, 0, (0, 0, 90, 90)),
    lambda p: bk.barrel(p, 600, 600, 400, (.9, .9)), lambda p: bk.barrel(p, 600, 600, 400, (.9, 1.2, .9)), lambda p: bk.barrel(p, 600, 600, 400, (.9, .5, .9), short=4),
])
def test_impossible_drawings_are_explained(draw) -> None:
    with pytest.raises(bk.BucketError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_every_number_has_its_name_and_one_is_marked() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="boardrow", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "pailcount"}, {"material": "pailcount", "count": 0}, {"material": "pailcount", "count": 101}, {"material": "pailcount", "count": True}, {"material": "pailcount", "count": 5, "lit": 6}, {"material": "pailcount", "count": 9, "box": [0, 0, 40, 40]},
    {"material": "boardrow"}, {"material": "boardrow", "items": _items(3)}, {"material": "boardrow", "items": _items(2, 3), "focus": 3}, {"material": "boardrow", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "mendsteps"}, {"material": "mendsteps", "items": ["甲"]}, {"material": "mendsteps", "items": ["甲", ""]}, {"material": "mendsteps", "items": ["甲", "乙"], "focus": 0}, {"material": "mendsteps", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "mendsteps", "items": ["甲", "乙"], "box": [0, 0, 200, 70]},
])
def test_impossible_materials_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match=r"[\u4e00-\u9fff]"):
        _render(**raw)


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
        if e.get("fill") in {"#FFD65C"}:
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
    board = {"deck": "bucket", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_bucket_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 640 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert all(contrast(c, ground) >= 4.5 for c in (bk.WHITE, bk.SUN) for ground in (bk.TEAL, bk.DEEP))


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["找出流程里的短板", "哪个环节拖了后腿", "交付流程的瓶颈在哪", "Find the weakest link first"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "bucket"


def test_does_not_push_others_aside() -> None:
    assert "bucket" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "bucket" not in _rank(**facts)[:5]
