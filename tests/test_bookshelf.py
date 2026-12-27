"""M27: the bookshelf style: one book is one, a spine is as high and a lying book as thick as its number."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import bookshelf_shapes as bk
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
PAGES = REFERENCES / "exemplars/bookshelf"
CASE = ROOT / "evals/m14/bookshelf/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/bookshelf.json").read_text("utf-8"))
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


@pytest.mark.parametrize("values", [(14, 19, 26, 33), (11000, 5400), (1, 5, 2, 4, 3, 6, 7)])
def test_a_spine_is_as_high_as_its_number(values: tuple[float, ...]) -> None:
    tops = bk.spines(Print(), values, (60, 100, 1100, 520), focus=1)
    assert [600 - y for _, y in tops] == pytest.approx([500 * v / max(values) for v in values])


def test_a_pile_is_as_thick_as_its_numbers_and_fills_its_box() -> None:
    values = (45, 25, 18, 12)
    books = bk.pile(Print(), values, (100, 80, 600, 500))
    assert [thick for _, thick in books] == pytest.approx([5 * v for v in values])
    assert books[-1][0] + books[-1][1] / 2 == pytest.approx(580)


@pytest.mark.parametrize("count", [1, 7, 46, 97, 106, 120])
def test_one_book_is_one(count: int, monkeypatch: pytest.MonkeyPatch) -> None:
    seen, real = [], bk.book
    monkeypatch.setattr(bk, "book", lambda *a, **k: seen.append(a) or real(*a, **k))
    gone, closed = tuple(range(1, count, 9)), tuple(range(5, count, 11))
    closed = tuple(i for i in closed if i not in gone)
    paper = Print()
    spots = bk.rack(paper, count, (500, 60, 740, 600), gone=gone, closed=closed)
    assert len(spots) == count and len(seen) == count - len(gone) - len(closed)
    assert len(_shapes(paper, bk.GAP)) == len(gone) and len(_shapes(paper, bk.WRAP)) == len(closed)
    assert all(514 <= x and x + wide <= 1226 for x, _, wide in spots)
    assert min(wide for *_, wide in spots) > 8


def test_neighbours_never_share_a_colour(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = []
    monkeypatch.setattr(bk, "book", lambda paper, x, y, w, h, color, **k: seen.append(color))
    end = bk.row(Print(), 0, 1200, 300, 200, seed=4)
    assert end <= 1201.2 and len(seen) > 20 and all(a != b for a, b in zip(seen, seen[1:]))


def test_a_row_looks_the_same_every_time() -> None:
    first, second = Print(), Print()
    for paper in (first, second):
        bk.row(paper, 0, 900, 300, 200, seed=8)
    assert first.paths() == second.paths()


@pytest.mark.parametrize("draw", [
    lambda p: bk.spines(p, (1,), (0, 0, 800, 600)), lambda p: bk.spines(p, (1, 90), (0, 0, 800, 600)), lambda p: bk.spines(p, (0, 3), (0, 0, 800, 600)), lambda p: bk.spines(p, (1, 2), (0, 0, 120, 600)),
    lambda p: bk.pile(p, (1,), (0, 0, 800, 600)), lambda p: bk.pile(p, (1, 10), (0, 0, 800, 100)),
    lambda p: bk.rack(p, 0, (0, 0, 800, 600)), lambda p: bk.rack(p, 121, (0, 0, 800, 600)), lambda p: bk.rack(p, 5, (0, 0, 800, 600), gone=(6,)), lambda p: bk.rack(p, 120, (0, 0, 200, 200)),
])
def test_impossible_shelves_are_explained(draw) -> None:
    with pytest.raises(bk.BookshelfError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


@pytest.mark.parametrize("material", ["bookspines", "bookpile"])
def test_materials_name_every_number_and_mark_one(material: str) -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material=material, focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


def test_words_on_a_lying_book_can_be_read() -> None:
    assert all(contrast(bk.PAGE_LIGHT, bk._cloth(i, 1)) >= 3 for i in range(1, 8))  # 28px bold and larger


@pytest.mark.parametrize("raw", [
    {"material": "bookrack"}, {"material": "bookrack", "count": 0}, {"material": "bookrack", "count": 121}, {"material": "bookrack", "count": True}, {"material": "bookrack", "count": 5, "done": 6}, {"material": "bookrack", "count": 5, "rest": "burnt"}, {"material": "bookrack", "count": 90, "box": [0, 0, 200, 200]},
    {"material": "bookspines"}, {"material": "bookspines", "items": _items(3)}, {"material": "bookspines", "items": _items(1, 60)}, {"material": "bookspines", "items": _items(2, 3), "focus": 0}, {"material": "bookspines", "items": _items(12345678, 23456789, 3), "box": [0, 0, 400, 400]},
    {"material": "bookpile"}, {"material": "bookpile", "items": _items(3)}, {"material": "bookpile", "items": _items(2, 3), "focus": 3}, {"material": "bookpile", "items": _items(10, 3), "box": [0, 0, 600, 90]},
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
        if e.get("fill") in {bk.RED}:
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
    board = {"deck": "bookshelf", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_bookshelf_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 660 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(bk.INK, bk.PAPER) >= 7 and contrast(bk.RED, bk.PAPER) >= 4.5
    assert contrast(bk.CREAM, bk.WALL) >= 7 and contrast("#F0BE5E", bk.WALL) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一个读书会的共读计划", "新员工的学习路径", "公司知识库的整理", "今年的书单", "Our reading group and its reading list"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "bookshelf"


def test_does_not_push_others_aside() -> None:
    assert "bookshelf" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "bookshelf" not in _rank(**facts)[:5]
