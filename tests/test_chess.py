"""M28: the chess style: one square is one, and a pawn has walked exactly as far as its number."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import chess_shapes as cs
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
PAGES = REFERENCES / "exemplars/chess"
CASE = ROOT / "evals/m14/chess/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/chess.json").read_text("utf-8"))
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


@pytest.mark.parametrize("values", [(8, 12, 19, 27), (11000, 5400), (1, 5, 2, 4, 3, 6)])
def test_a_pawn_walks_exactly_as_far_as_its_number(values: tuple[float, ...]) -> None:
    ends = cs.lanes(Print(), values, (100, 60, 900, 600))
    assert [x - 100 for x, _ in ends] == pytest.approx([900 * v / max(values) for v in values])


@pytest.mark.parametrize("count", [4, 7, 46, 64, 97, 100, 120])
def test_one_square_is_one(count: int) -> None:
    paper, marked = Print(), (1, count)
    spots = cs.squares(paper, count, (500, 60, 700, 600), marked=marked)
    drawn = sum(len(_shapes(paper, tone)) for tone in (cs.LIGHT, cs.GREEN))
    assert len(spots) == len(set(spots)) == drawn + 2 == count
    assert all(500 <= x and x + w <= 1200.01 and 60 <= y and y + h <= 660.01 for x, y, w, h in spots)


def test_things_further_back_are_smaller() -> None:
    at = cs.field(Print(), 350)
    (_, near, a), (_, back, b) = at(0, 1.2), at(0, 3)
    assert near > back > 350 and a > b and a / b == pytest.approx(3 / 1.2)


@pytest.mark.parametrize("kind", cs.KINDS)
def test_a_piece_is_as_high_as_it_says(kind: str) -> None:
    paper = Print()
    cs.piece(paper, kind, 600, 650, 1.0, foot=False)
    points = [p for _, shapes in paper.layers for s in shapes for p in s]
    assert 650 - min(y for _, y in points) == pytest.approx(cs.HEIGHT[kind], abs=3)
    assert max(y for _, y in points) <= 650.5


def test_a_toppled_piece_lies_down() -> None:
    paper = Print()
    cs.piece(paper, "king", 300, 500, 1.0, turn=math.pi / 2)
    points = [p for _, shapes in paper.layers for s in shapes for p in s]
    assert max(x for x, _ in points) - min(x for x, _ in points) > 500 and max(y for _, y in points) - min(y for _, y in points) < 200


def test_nothing_leaves_the_page() -> None:
    paper = Print()
    at = cs.field(paper, 350)
    cs.cast(paper, "king", *at(-1.6, 1.1))
    cs.piece(paper, "king", 1270, 700, 1.2)
    points = [p for _, shapes in paper.layers for s in shapes for p in s]
    assert all(-0.01 <= x <= 1280.01 and -0.01 <= y <= 720.01 for x, y in points)


@pytest.mark.parametrize("draw", [
    lambda p: cs.squares(p, 3, (0, 0, 800, 600)), lambda p: cs.squares(p, 121, (0, 0, 800, 600)), lambda p: cs.squares(p, 9, (0, 0, 800, 600), marked=(10,)), lambda p: cs.squares(p, 100, (0, 0, 200, 200)),
    lambda p: cs.lanes(p, (1,), (0, 0, 800, 600)), lambda p: cs.lanes(p, (1, 90), (0, 0, 800, 600)), lambda p: cs.lanes(p, (1, 2), (0, 0, 200, 600)), lambda p: cs.lanes(p, (1, 2, 3), (0, 0, 800, 120)),
    lambda p: cs.lineup(p, ("pawn",), (0, 0, 800, 600)), lambda p: cs.lineup(p, ("pawn", "camel"), (0, 0, 800, 600)), lambda p: cs.lineup(p, ("pawn", "king"), (0, 0, 60, 60)),
])
def test_impossible_boards_are_explained(draw) -> None:
    with pytest.raises(cs.ChessError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_lanes_name_every_number_and_mark_one() -> None:
    words = {w.text: w.get("fill") for w in ET.fromstring(_render(material="boardlanes", focus=1, items=_items(1200, 800))).iter("text")}
    assert set(words) == {"第1个", "1,200", "第2个", "800"} and words["1,200"] != words["800"]


@pytest.mark.parametrize("raw", [
    {"material": "boardsquares"}, {"material": "boardsquares", "count": 3}, {"material": "boardsquares", "count": 121}, {"material": "boardsquares", "count": True}, {"material": "boardsquares", "count": 5, "marked": 6}, {"material": "boardsquares", "count": 90, "box": [0, 0, 160, 160]},
    {"material": "boardlanes"}, {"material": "boardlanes", "items": _items(3)}, {"material": "boardlanes", "items": _items(1, 60)}, {"material": "boardlanes", "items": _items(2, 3), "focus": 3}, {"material": "boardlanes", "items": _items(12345678, 23456789), "box": [0, 0, 400, 400]},
    {"material": "chesslineup"}, {"material": "chesslineup", "items": [{"name": "甲"}]}, {"material": "chesslineup", "items": [{"name": "甲"}, {"name": "乙", "piece": "camel"}]}, {"material": "chesslineup", "items": [{"name": "甲"}, {"name": "乙"}], "focus": 0}, {"material": "chesslineup", "items": [{"name": "一个特别特别长的名字"}, {"name": "乙"}], "box": [0, 0, 300, 300]},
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
        if e.get("fill") in {cs.RED, cs.CLAY}:
            for ring in re.findall(r"M([^MZ]+)Z", e.get("d")):
                q = [tuple(map(float, p.split())) for p in ring.split("L")]
                area += abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2
    assert area <= 0.05 * 1280 * 720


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
    board = {"deck": "chess", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一层一层来", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_chess_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 720 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(cs.INK, cs.PAPER) >= 7 and contrast(cs.RED, cs.PAPER) >= 4.5
    assert contrast(cs.CREAM, cs.DUSK) >= 4.5 and contrast(cs.CREAM, cs.GREEN) >= 7
    assert contrast(cs.INK, "#E9B878") >= 7 and contrast(cs.RED, "#E9B878") >= 3


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一场价格战怎么应", "年度采购谈判", "和三家竞争对手的攻守", "我们的竞争策略", "How we answer a price war"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "chess"


def test_does_not_push_others_aside() -> None:
    assert "chess" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "chess" not in _rank(**facts)[:5]
