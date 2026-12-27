"""M26: the cake style: what is cut out is the share, a layer is as thick as its number, one candle is one."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import cake_shapes as ck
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
PAGES = REFERENCES / "exemplars/cake"
CASE = ROOT / "evals/m14/cake/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/cake.json").read_text("utf-8"))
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


def _area(shapes) -> float:
    return sum(abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2 for q in shapes)


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("share", [0.05, 0.09, 0.18, 0.5, 0.75])
def test_what_is_cut_out_is_exactly_the_share(share: float) -> None:
    cake = ck.Cake(640, 300, 260, 160)
    a, b = ck.cut(Print(), cake, share, berries=0)
    assert (b - a) / (2 * ck.PI) == pytest.approx(share)
    whole, rest = Print(), Print()
    ck.wedge(whole, cake, 0, 2 * ck.PI, drip=False, piping=False)
    ck.wedge(rest, cake, b, a + 2 * ck.PI, drip=False, piping=False)
    top = lambda paper: max((q for c, s in paper.layers if c == ck.CHOCOLATE for q in s if len(q) > 12), key=lambda q: _area([q]))  # noqa: E731
    assert _area([top(rest)]) / _area([top(whole)]) == pytest.approx(1 - share, abs=0.012)


@pytest.mark.parametrize("values", [(35, 30, 20, 15), (1, 1), (5, 3, 2, 4, 1, 6)])
def test_every_piece_is_as_large_as_its_number(values: tuple[float, ...], monkeypatch: pytest.MonkeyPatch) -> None:
    seen, wedge = [], ck.wedge
    monkeypatch.setattr(ck, "wedge", lambda p, cake, a, b, **k: seen.append((a, b)) or wedge(p, cake, a, b, **k))
    places = ck.slices(Print(), ck.Cake(640, 300, 260, 120, 0.5), values, focus=1)
    assert len(places) == len(values)
    spans = [b - a for a, b in sorted(seen)]
    assert [v / (2 * ck.PI) for v in spans] == pytest.approx([v / sum(values) for v in values])


def test_a_layer_is_as_thick_as_its_number() -> None:
    levels = ck.sponge(Print(), (40, 15, 11), (300, 100, 400, 528), focus=1)
    assert [low - top for top, low in levels] == pytest.approx([320, 120, 88])
    assert levels[0][1] == pytest.approx(628) and levels[-1][0] == pytest.approx(100)


@pytest.mark.parametrize(("count", "lit"), [(12, 12), (1, 0), (4, 3), (46, 10), (60, 60)])
def test_one_candle_is_one(count: int, lit: int) -> None:
    paper, cake = Print(), ck.Cake(640, 300, 260, 120, 0.34)
    spots = ck.candles(paper, count, lit, cake)
    assert len({(round(x, 1), round(y, 1)) for x, y in spots}) == count
    assert len(_shapes(paper, "#EE8A2A")) == lit
    assert all(((x - 640) / 260) ** 2 + ((y - 300) / (260 * 0.34)) ** 2 <= 0.75 for x, y in spots)


def test_berries_stay_off_the_cut() -> None:
    cake = ck.Cake(640, 300, 260, 160)
    assert ck.on_top(Print(), cake, 0, 2 * ck.PI, 12) == 12
    assert ck.on_top(Print(), cake, 0, ck.PI, 12) in (5, 6)
    assert ck.on_top(Print(), cake, 0, 0.2, 12) == 0


def test_the_inside_shows_only_where_the_cake_lies_behind_the_cut() -> None:
    cake = ck.Cake(640, 300, 260, 160)
    front, back = Print(), Print()
    ck.wedge(front, cake, -ck.PI / 2 - 0.4, -ck.PI / 2 + 0.4)  # its tip points at us
    ck.wedge(back, cake, ck.PI / 2 - 0.4, ck.PI / 2 + 0.4)  # its rim faces us
    crumbs = lambda paper: len(_shapes(paper, ck.mix(ck.CHOCOLATE, ck.INK, 0.2)))  # noqa: E731
    assert crumbs(front) > 10 and crumbs(back) == 0


@pytest.mark.parametrize("draw", [
    lambda p: ck.cut(p, ck.Cake(0, 0, 100, 50), 1), lambda p: ck.cut(p, ck.Cake(0, 0, 100, 50), -0.1), lambda p: ck.wedge(p, ck.Cake(0, 0, 100, 50), 1, 1), lambda p: ck.wedge(p, ck.Cake(0, 0, 100, 50), 0, 7),
    lambda p: ck.slices(p, ck.Cake(0, 0, 100, 50), ()), lambda p: ck.slices(p, ck.Cake(0, 0, 100, 50), (1,) * 8), lambda p: ck.slices(p, ck.Cake(0, 0, 100, 50), (0, 3)), lambda p: ck.slices(p, ck.Cake(0, 0, 100, 50), (1, 99)),
    lambda p: ck.sponge(p, (1, 90), (0, 0, 400, 400)), lambda p: ck.sponge(p, (1, 2), (0, 0, 100, 400)), lambda p: ck.candles(p, 61, 1, ck.Cake(0, 0, 100, 50)), lambda p: ck.candles(p, 5, 6, ck.Cake(0, 0, 100, 50)),
])
def test_impossible_cakes_are_explained(draw) -> None:
    with pytest.raises(ck.CakeError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_materials_name_every_number_and_mark_one() -> None:
    words = list(ET.fromstring(_render(material="wedges", unit="%", focus=2, items=_items(70, 30))).iter("text"))
    assert [w.text for w in words] == ["70%", "第1个", "30%", "第2个"]
    assert [w.get("fill") for w in words[::2]] == [STYLE["palette"][c] for c in ("text", "accent")]
    words = list(ET.fromstring(_render(material="sponge", focus=1, items=_items(1200, 800))).iter("text"))
    assert [w.text for w in words] == ["第1个", "1,200", "第2个", "800"]
    assert words[1].get("fill") == STYLE["palette"]["accent"]


def test_materials_hand_on_their_numbers(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = []
    monkeypatch.setattr(ck, "candles", lambda p, count, lit, *a, **k: seen.append((count, lit)))
    _render(material="candles", count=30, lit=12)
    _render(material="candles", count=7)
    assert seen == [(30, 12), (7, 7)]


@pytest.mark.parametrize("raw", [
    {"material": "wedges"}, {"material": "wedges", "items": _items(3)}, {"material": "wedges", "items": _items(1, 2, 3, 4, 5, 6, 7)}, {"material": "wedges", "items": _items(1, 99)}, {"material": "wedges", "items": _items(2, 3), "focus": 3}, {"material": "wedges", "items": _items(2, 3), "box": [0, 0, 300, 300]},
    {"material": "sponge"}, {"material": "sponge", "items": _items(3)}, {"material": "sponge", "items": _items(1, 60)}, {"material": "sponge", "items": _items(2, 3), "focus": 0}, {"material": "sponge", "items": _items(2, 3), "box": [0, 0, 300, 400]},
    {"material": "candles"}, {"material": "candles", "count": 0}, {"material": "candles", "count": 61}, {"material": "candles", "count": True}, {"material": "candles", "count": 5, "lit": 6}, {"material": "candles", "count": 9, "box": [0, 0, 230, 120]},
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
        if e.get("fill") in {ck.RED, ck.WINE}:
            for ring in re.findall(r"M([^MZ]+)Z", e.get("d")):
                q = [tuple(map(float, p.split())) for p in ring.split("L")]
                area += abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2
    assert area <= 0.02 * 1280 * 720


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
    board = {"deck": "cake", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["切一块给你", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_cake_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 520 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(ck.INK, ck.WALL) >= 7 and contrast(ck.RED, ck.WALL) >= 3
    assert contrast(ck.CREAM, ck.NIGHT) >= 7 and contrast(ck.GLOW, ck.NIGHT) >= 7


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一家甜品店的分成方案", "合伙开店，利润怎么分", "给小朋友的生日派对", "一款草莓巧克力的下午茶", "How a patisserie does profit sharing"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "cake"


def test_does_not_push_others_aside() -> None:
    assert "cake" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "cake" not in _rank(**facts)[:5]
