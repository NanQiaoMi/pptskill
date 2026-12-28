"""M34: the abacus style: the beads that are pushed to the beam say the number on the page."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import abacus_shapes as ab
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
PAGES = REFERENCES / "exemplars/abacus"
CASE = ROOT / "evals/m14/abacus/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/abacus.json").read_text("utf-8"))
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


def _read(calls: list[tuple], rods: int) -> int:
    """Read an abacus the way a person does: which beads touch the beam, five each above it and one each below."""
    red = [(x, y) for x, y, color in calls if color == ab.RED]
    columns = sorted({round(x, 2) for x, _, _ in calls})
    assert len(columns) == rods and len(calls) == 7 * rods
    number = 0
    for column in columns:
        ys = sorted(y for x, y, _ in calls if round(x, 2) == column)
        upper, lower = ys[:2], ys[2:]
        mine = [y for x, y in red if round(x, 2) == column]
        number = number * 10 + 5 * sum(y in upper for y in mine) + sum(y in lower for y in mine)
        ups, downs = [y for y in upper if y in mine], [y for y in lower if y in mine]
        assert ups == upper[2 - len(ups):] and downs == lower[: len(downs)]  # those that count lie at the beam
    return number


@pytest.mark.parametrize("number, rods", [(12870, 7), (0, 7), (4, 7), (9999999, 7), (56, 4), (1234567890123, 13)])
def test_the_abacus_says_the_number(number: int, rods: int, monkeypatch) -> None:
    calls, real = [], ab.bead
    monkeypatch.setattr(ab, "bead", lambda paper, x, y, w, h, color=ab.RED: (calls.append((x, y, color)), real(paper, x, y, w, h, color)))
    paper = Print()
    ab.counting_frame(paper, number, 640, 360, 700, rods=rods, shade=None)
    assert _read(calls, rods) == number
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert (x0, x1) == pytest.approx((290, 990), abs=0.5) and (y0 + y1) / 2 == pytest.approx(360, abs=0.5)


@pytest.mark.parametrize("values, cell", [((4800, 3600, 2700, 1770), 300), ((11000, 5400), 1000), ((3, 5, 2, 4, 3, 6, 1), None), ((70, 64), None)])
def test_heights_follow_the_numbers(values: tuple[float, ...], cell: float | None) -> None:
    paper = Print()
    spots = ab.strung(paper, values, (40, 100, 1200, 520), focus=1, cell=cell)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 39 and x1 <= 1241 and y0 >= 99 and y1 <= 621
    a, b = max(values), min(values)
    tops = dict(zip(values, (top for _, top in spots)))
    foot = tops[a] + (tops[b] - tops[a]) * a / (a - b)
    assert [(foot - top) / (foot - tops[a]) for _, top in spots] == pytest.approx([v / a for v in values])
    assert 530 < foot < 621
    assert _bounds(_shapes(paper, ab.RED, ab.BUTTER))[1] == pytest.approx(min(top for _, top in spots), abs=0.1)


@pytest.mark.parametrize("count, lit", [(46, 10), (1, 0), (100, 100), (9, 4), (30, 22)])
def test_one_bead_is_one_and_those_that_count_are_on_the_left(count: int, lit: int, monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(ab, "bead", lambda paper, x, y, w, h, color=ab.RED: calls.append((x, y, color)))
    paper = Print()
    ab.counted(paper, count, lit, (100, 50, 640, 620))
    assert len({(x, y) for x, y, _ in calls}) == count and sum(c == ab.RED for *_, c in calls) == lit
    for row in {y for _, y, _ in calls}:
        here = sorted((x, c) for x, y, c in calls if y == row)
        assert len(here) <= 10 and [c for _, c in here] == sorted((c for _, c in here), key=lambda c: c != ab.RED)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 99 and x1 <= 741 and y0 >= 49 and y1 <= 671


def test_the_pages_count_what_they_say() -> None:
    def beads(page: Path, color: str) -> int:
        return sum(len(re.findall("M", e.get("d"))) for e in ET.parse(page).getroot().iter(f"{SVG}path") if e.get("fill") == color)

    assert beads(CASE / "05_sync.svg", ab.SHINE[ab.RED]) == 36 and beads(CASE / "05_sync.svg", ab.SHINE[ab.BUTTER]) == 10
    assert beads(PAGES / "big-kpi.svg", ab.SHINE[ab.RED]) == 22 and beads(PAGES / "big-kpi.svg", ab.SHINE[ab.WALNUT]) == 8


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6), (5, 1), (2, 1)])
def test_every_step_moves_one_more_bead(steps: int, focus: int | None, monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(ab, "bead", lambda paper, x, y, w, h, color=ab.RED: calls.append((x, y, color)))
    paper = Print()
    spots = ab.moved(paper, steps, (60, 100, 1160, 420), focus=focus)
    cell = 1160 / steps
    assert [x for x, _ in spots] == pytest.approx([60 + cell * (i + 0.5) for i in range(steps)])
    done = focus or steps
    for i, (mid, _) in enumerate(spots, 1):
        here = [c for x, _, c in calls if x == pytest.approx(mid)]
        assert len(here) == steps and sum(c != ab.WALNUT for c in here) == (i if i <= done else 0)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 59 and x1 <= 1221 and y0 >= 99 and y1 <= 521


@pytest.mark.parametrize("draw", [
    lambda p: ab.strung(p, (1,), (0, 0, 800, 600)), lambda p: ab.strung(p, (0, 2), (0, 0, 800, 600)), lambda p: ab.strung(p, (1, 2), (0, 0, 60, 600)), lambda p: ab.strung(p, (1, 900), (0, 0, 800, 600)), lambda p: ab.strung(p, (1, 200), (0, 0, 800, 600), cell=1),
    lambda p: ab.moved(p, 1, (0, 0, 800, 300)), lambda p: ab.moved(p, 7, (0, 0, 800, 300)), lambda p: ab.moved(p, 3, (0, 0, 800, 40)), lambda p: ab.moved(p, 3, (0, 0, 800, 300), focus=4),
    lambda p: ab.counted(p, 0, 0, (0, 0, 800, 600)), lambda p: ab.counted(p, 101, 5, (0, 0, 800, 600)), lambda p: ab.counted(p, 5, 6, (0, 0, 800, 600)), lambda p: ab.counted(p, 60, 0, (0, 0, 90, 90)),
    lambda p: ab.counting_frame(p, 12345678, 600, 400, 700), lambda p: ab.counting_frame(p, -5, 600, 400, 700), lambda p: ab.counting_frame(p, "1.5", 600, 400, 700),
])
def test_impossible_drawings_are_explained(draw) -> None:
    with pytest.raises(ab.AbacusError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_every_number_has_its_name_and_one_is_marked() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="beadrow", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "beadcount"}, {"material": "beadcount", "count": 0}, {"material": "beadcount", "count": 101}, {"material": "beadcount", "count": True}, {"material": "beadcount", "count": 5, "lit": 6}, {"material": "beadcount", "count": 9, "box": [0, 0, 40, 40]},
    {"material": "beadrow"}, {"material": "beadrow", "items": _items(3)}, {"material": "beadrow", "items": _items(2, 3), "focus": 3}, {"material": "beadrow", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "beadsteps"}, {"material": "beadsteps", "items": ["甲"]}, {"material": "beadsteps", "items": ["甲", ""]}, {"material": "beadsteps", "items": ["甲", "乙"], "focus": 0}, {"material": "beadsteps", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "beadsteps", "items": ["甲", "乙"], "box": [0, 0, 200, 70]},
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
        if e.get("fill") in {"#FFD054"}:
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
    board = {"deck": "abacus", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_abacus_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 620 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert all(contrast(c, felt) >= 4.5 for c in (ab.CREAM, ab.GOLD) for felt in (ab.GREEN, ab.DEEP))


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["上个月的账目，一笔一笔算", "月底对账：每一笔都要对得上", "记账三个月之后", "Reconcile the accounts, penny by penny"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "abacus"


def test_does_not_push_others_aside() -> None:
    assert "abacus" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "abacus" not in _rank(**facts)[:5]
