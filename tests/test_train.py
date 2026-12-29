"""M35: the train style: as many wagons are coupled and loaded as the page says."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import train_shapes as tn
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
PAGES = REFERENCES / "exemplars/train"
CASE = ROOT / "evals/m14/train/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/train.json").read_text("utf-8"))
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


@pytest.mark.parametrize("values, cell", [((9, 6, 4, 2), 1), ((11000, 5400), 1000), ((3, 5, 2, 4, 3, 6, 1), None), ((70, 64), None)])
def test_crates_are_as_high_as_the_numbers(values: tuple[float, ...], cell: float | None, monkeypatch) -> None:
    paper, piles, real = Print(), [], tn.crates
    monkeypatch.setattr(tn, "crates", lambda paper, mid, foot, wide, tall, each, color=tn.CRATE: (piles.append((foot, tall, each, color)), real(paper, mid, foot, wide, tall, each, color)))
    spots = tn.cargo(paper, values, (40, 100, 1200, 520), focus=1, cell=cell)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 39 and x1 <= 1241 and y0 >= 99 and y1 <= 621
    most, tall = max(values), max(t for _, t, _, _ in piles)
    assert [t / tall for _, t, _, _ in piles] == pytest.approx([v / most for v in values])
    assert [foot - t for foot, t, _, _ in piles] == pytest.approx([top for _, top in spots]) and y0 == pytest.approx(min(top for _, top in spots), abs=0.1)
    assert [c == tn.RED for *_, c in piles] == [i == 0 for i in range(len(values))]
    if cell:
        assert all(each / tall == pytest.approx(cell / most) for _, _, each, _ in piles)


@pytest.mark.parametrize("count, lit, across", [(40, 28, 8), (1, 0, 10), (1, 1, 10), (100, 100, 10), (9, 4, None), (46, 10, 8)])
def test_as_many_wagons_are_loaded_as_it_says(count: int, lit: int, across: int | None, monkeypatch) -> None:
    paper = Print()
    spots = tn.rakes(paper, count, lit, (100, 50, 800, 620), across=across)
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 99 and x1 <= 901 and y0 >= 49 and y1 <= 671 and len(set(spots)) == count
    calls = []
    monkeypatch.setattr(tn, "_small", lambda paper, x, rail, wide, color, loaded: calls.append((color, loaded)))
    tn.rakes(Print(), count, lit, (100, 50, 800, 620), across=across)
    assert calls == [(tn.RED, True)] * lit + [(tn.PLAIN, False)] * (count - lit)


@pytest.mark.parametrize("steps, focus", [(2, None), (4, 3), (6, 6), (5, 1), (2, 1)])
def test_wagons_are_coupled_up_to_the_step_it_is_about(steps: int, focus: int | None, monkeypatch) -> None:
    wagons, links, hooks = [], [], []
    monkeypatch.setattr(tn, "wagon", lambda paper, x, rail, color, load, k: wagons.append((x, color, load)))
    monkeypatch.setattr(tn, "link", lambda paper, x0, x1, rail, k: links.append((x0, x1)))
    monkeypatch.setattr(tn, "hook", lambda paper, x, rail, way, k: hooks.append(x))
    tn.shunt(Print(), steps, (60, 100, 1160, 420), focus=focus)
    done = focus or steps
    mids = [60 + 1160 / steps * (i + 0.5) for i in range(steps)]
    assert [x for x, _, _ in wagons] == pytest.approx(mids)
    assert [bool(load) for *_, load in wagons] == [i < done for i in range(steps)] and [c == tn.RED for _, c, _ in wagons] == [i + 1 == focus for i in range(steps)]
    assert len(links) == done - 1 and all(mids[i] < a < b < mids[i + 1] for i, (a, b) in enumerate(links))
    assert not hooks or min(hooks) > mids[done - 1]


@pytest.mark.parametrize("steps", [2, 4, 6])
def test_steps_stay_in_their_box(steps: int) -> None:
    paper = Print()
    spots = tn.shunt(paper, steps, (60, 100, 1160, 420))
    x0, y0, x1, y1 = _bounds(_shapes(paper))
    assert x0 >= 59 and x1 <= 1221 and y0 >= 99 and y1 <= 521
    assert min(top for _, top in spots) == pytest.approx(y0, abs=8)


def test_a_load_stays_on_its_wagon_and_the_wheels_on_the_rail() -> None:
    for load in tn.LOADS:
        paper = Print()
        tn.wagon(paper, 640, 600, tn.BLUE, load)
        x0, _, x1, y1 = _bounds(_shapes(paper))
        assert x0 >= 640 - 82 and x1 <= 640 + 82 and y1 == pytest.approx(600, abs=0.2)


@pytest.mark.parametrize("draw", [
    lambda p: tn.cargo(p, (1,), (0, 0, 800, 600)), lambda p: tn.cargo(p, (0, 2), (0, 0, 800, 600)), lambda p: tn.cargo(p, (1, 2), (0, 0, 60, 600)), lambda p: tn.cargo(p, (1, 900), (0, 0, 800, 600)), lambda p: tn.cargo(p, (1, 200), (0, 0, 800, 600), cell=1),
    lambda p: tn.shunt(p, 1, (0, 0, 800, 300)), lambda p: tn.shunt(p, 7, (0, 0, 800, 300)), lambda p: tn.shunt(p, 3, (0, 0, 800, 30)), lambda p: tn.shunt(p, 3, (0, 0, 800, 300), focus=4),
    lambda p: tn.rakes(p, 0, 0, (0, 0, 800, 600)), lambda p: tn.rakes(p, 101, 5, (0, 0, 800, 600)), lambda p: tn.rakes(p, 5, 6, (0, 0, 800, 600)), lambda p: tn.rakes(p, 60, 0, (0, 0, 90, 90)), lambda p: tn.wagon(p, 0, 0, load="lions"),
])
def test_impossible_drawings_are_explained(draw) -> None:
    with pytest.raises(tn.TrainError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_every_number_has_its_name_and_one_is_marked() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="cargorow", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "wagoncount"}, {"material": "wagoncount", "count": 0}, {"material": "wagoncount", "count": 101}, {"material": "wagoncount", "count": True}, {"material": "wagoncount", "count": 5, "lit": 6}, {"material": "wagoncount", "count": 9, "box": [0, 0, 40, 40]},
    {"material": "cargorow"}, {"material": "cargorow", "items": _items(3)}, {"material": "cargorow", "items": _items(2, 3), "focus": 3}, {"material": "cargorow", "items": _items(12345678, 23456789, 3000000), "box": [0, 0, 400, 400]},
    {"material": "couplesteps"}, {"material": "couplesteps", "items": ["甲"]}, {"material": "couplesteps", "items": ["甲", ""]}, {"material": "couplesteps", "items": ["甲", "乙"], "focus": 0}, {"material": "couplesteps", "items": ["一个特别特别特别特别长的名字", "乙"], "box": [0, 0, 500, 300]}, {"material": "couplesteps", "items": ["甲", "乙"], "box": [0, 0, 200, 70]},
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
        if e.get("fill") in {"#A81E2A"}:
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
    board = {"deck": "train", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_train_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 660 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert all(contrast(c, sky) >= 4.5 for c in (tn.INK, tn.MADDER) for sky in (tn.CREAM, tn.APRICOT))


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["上线前还有哪个模块没接好", "五个模块的集成测试进展", "货车编组的一天", "Hook up the last wagon"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "train"


def test_does_not_push_others_aside() -> None:
    assert "train" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "train" not in _rank(**facts)[:5]
