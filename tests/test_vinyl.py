"""M28: the vinyl style: one ring is one song, the needle stands where the playing stopped, and a pile is as high as its number."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import vinyl_shapes as vs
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
PAGES = REFERENCES / "exemplars/vinyl"
CASE = ROOT / "evals/m14/vinyl/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/vinyl.json").read_text("utf-8"))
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


@pytest.mark.parametrize("values", [(600, 1500, 2600, 4200), (11000, 5400), (3, 5, 2, 4, 3, 6, 7)])
def test_a_pile_is_as_high_as_its_number(values: tuple[float, ...]) -> None:
    spots = vs.stacks(Print(), values, (60, 100, 1100, 420))
    up = [520 - y for _, y in spots]
    assert [u / max(up) for u in up] == pytest.approx([v / max(values) for v in values])


@pytest.mark.parametrize("share", [0, 0.18, 0.5, 0.62, 1])
def test_the_needle_stands_where_the_playing_stopped(share: float) -> None:
    paper = Print()
    x, y = vs.played(paper, 600, 360, 300, share)
    out, inner = 300 * vs.OUTER, 300 * vs.INNER
    assert (out - math.hypot(x - 600, y - 360)) / (out - inner) == pytest.approx(share, abs=1e-6)


@pytest.mark.parametrize("tracks", [2, 4, 6])
def test_every_song_has_a_ring_of_the_same_width(tracks: int) -> None:
    middles = [vs.ring(Print(), 0, 0, 300, tracks, song) for song in range(1, tracks + 1)]
    steps = [a - b for a, b in zip(middles, middles[1:])]
    assert all(s == pytest.approx(300 * (vs.OUTER - vs.INNER) / tracks) for s in steps)
    assert vs.track(300, tracks, tracks + 1) == pytest.approx(300 * vs.INNER)


@pytest.mark.parametrize("count", [1, 2, 7, 40, 46, 97, 100])
def test_one_sleeve_is_one_and_none_touch(count: int) -> None:
    box, paper = (500, 40, 740, 640), Print()
    spots = vs.crate(paper, count, box, lit=count // 2)
    assert len(spots) == count
    assert all(500 <= x and x + a <= 1240 and 40 <= y and y + b <= 680 for x, y, a, b in spots)
    assert all(abs(p[0] - q[0]) > p[2] or abs(p[1] - q[1]) > p[3] for i, p in enumerate(spots) for q in spots[:i])


@pytest.mark.parametrize("cover", vs.COVERS)
def test_every_cover_stays_on_its_sleeve(cover: str) -> None:
    paper = Print()
    vs.sleeve(paper, 400, 300, 200, cover, shadow=None)
    points = [p for _, shapes in paper.layers for s in shapes for p in s]
    assert all(299.5 <= x <= 500.5 and 199.5 <= y <= 400.5 for x, y in points)


@pytest.mark.parametrize("draw", [
    lambda p: vs.stacks(p, (1,), (0, 0, 800, 600)), lambda p: vs.stacks(p, (1, 900), (0, 0, 800, 600)), lambda p: vs.stacks(p, (1, 2), (0, 0, 100, 600)),
    lambda p: vs.crate(p, 0, (0, 0, 800, 600)), lambda p: vs.crate(p, 101, (0, 0, 800, 600)), lambda p: vs.crate(p, 5, (0, 0, 800, 600), lit=6), lambda p: vs.crate(p, 100, (0, 0, 160, 160)),
    lambda p: vs.songs(p, 1, (0, 0, 800, 500)), lambda p: vs.songs(p, 7, (0, 0, 800, 500)), lambda p: vs.songs(p, 3, (0, 0, 200, 60)),
    lambda p: vs.ring(p, 0, 0, 200, 4, 5), lambda p: vs.played(p, 0, 0, 200, 1.2), lambda p: vs.sleeve(p, 0, 0, 100, "band"), lambda p: vs.tonearm(p, (0, 0), (20, 20)), lambda p: vs.bands(p, 600, 300, 100, 52),
])
def test_impossible_records_are_explained(draw) -> None:
    with pytest.raises(vs.VinylError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_piles_name_every_number_and_mark_one() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="vinylstacks", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "vinylcrate"}, {"material": "vinylcrate", "count": 0}, {"material": "vinylcrate", "count": 101}, {"material": "vinylcrate", "count": True}, {"material": "vinylcrate", "count": 5, "lit": 6}, {"material": "vinylcrate", "count": 90, "box": [0, 0, 150, 150]},
    {"material": "vinylstacks"}, {"material": "vinylstacks", "items": _items(3)}, {"material": "vinylstacks", "items": _items(1, 200)}, {"material": "vinylstacks", "items": _items(2, 3), "focus": 3}, {"material": "vinylstacks", "items": _items(12345678, 23456789, 3), "box": [0, 0, 400, 400]},
    {"material": "vinylsongs"}, {"material": "vinylsongs", "items": ["甲"]}, {"material": "vinylsongs", "items": ["甲", ""]}, {"material": "vinylsongs", "items": ["甲", "乙"], "focus": 0}, {"material": "vinylsongs", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]},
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
        if e.get("fill") in {vs.RED}:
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
    board = {"deck": "vinyl", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_vinyl_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 700 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(vs.BROWN, vs.CREAM) >= 7 and contrast(vs.RED, vs.CREAM) >= 4.5
    assert contrast(vs.CREAM, vs.TEAL) >= 4.5
    assert contrast(vs.BROWN, vs.YELLOW) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一家唱片店的第十年", "城市音乐节复盘", "一支乐队的三十年", "黑胶爱好者的一次聚会", "How a small record shop kept its vinyl record wall"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "vinyl"


def test_does_not_push_others_aside() -> None:
    assert "vinyl" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "vinyl" not in _rank(**facts)[:5]
