"""M26: the matchstick style: how far a match has burnt is the number, a flame is as high as its number, one match is one."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import match_shapes as ma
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
PAGES = REFERENCES / "exemplars/matchstick"
CASE = ROOT / "evals/m14/matchstick/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/matchstick.json").read_text("utf-8"))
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


@pytest.mark.parametrize("burnt", [0.0, 0.06, 0.35, 0.8, 1.0])
def test_a_match_is_burnt_exactly_as_far_as_its_number(burnt: float) -> None:
    paper = Print()
    x, y = ma.match(paper, 200, 400, 800, 16, 0.0, burnt=burnt, lit=True, fire=60)
    assert (x, y) == pytest.approx((200 + 800 * burnt, 400))
    wood = [px for shape in _shapes(paper, ma.WOOD) for px, _ in shape]
    if burnt < 1:
        assert max(wood) == pytest.approx(1000)
        assert min(wood) == pytest.approx(200 + max(8, 800 * burnt))
    else:
        assert not wood


def test_the_chart_puts_every_flame_at_its_number() -> None:
    tips = ma.burning(Print(), (35, 80, 55), 100, (200, 100, 800, 400), focus=2)
    assert [x for x, _ in tips] == pytest.approx([480, 840, 640])
    assert [x for x, _ in ma.burning(Print(), (30, 60), 60, (0, 0, 600, 200))] == pytest.approx([300, 600])


@pytest.mark.parametrize("values", [(11000, 5400), (5, 21), (1, 2, 3, 4, 5)])
def test_a_flame_is_as_high_as_its_number(values: tuple[float, ...]) -> None:
    paper, box = Print(), (100, 60, 900, 600)
    tips = ma.flames(paper, values, box)
    foot = 60 + 600 - 150
    assert [foot - y for _, y in tips] == pytest.approx([450 * v / max(values) for v in values])
    tops = sorted(min(y for _, y in shape) for shape in _shapes(paper, ma.FIRE))
    assert tops == pytest.approx(sorted(y for _, y in tips), abs=2)


@pytest.mark.parametrize(("count", "used", "columns"), [(20, 17, 10), (100, 9, 25), (7, 7, 7), (13, 0, 5)])
def test_one_match_is_one(count: int, used: int, columns: int) -> None:
    paper = Print()
    heads = ma.tray(paper, count, used, (0, 0, 1200, 640), columns)
    assert len(heads) == len({(round(x), round(y)) for x, y in heads}) == count
    assert len(_shapes(paper, ma.RED)) == count - used


def test_each_match_lights_the_next() -> None:
    tips = ma.relay(Print(), (0.6, 0.4, 0.2, 0.05), (0, 0, 1200, 400))
    levels = [y for _, y in tips]
    assert levels == sorted(levels, reverse=True) and levels[0] > levels[-1] + 100


def test_light_stays_in_its_window() -> None:
    paper = Print()
    ma.glow(paper, 100, 100, 300, box=(50, 40, 400, 300))
    points = [p for _, shapes in paper.layers for shape in shapes for p in shape]
    assert all(49.9 <= x <= 450.1 and 39.9 <= y <= 340.1 for x, y in points)


@pytest.mark.parametrize("draw", [
    lambda p: ma.match(p, 0, 0, 100, 10, burnt=1.2), lambda p: ma.match(p, 0, 0, 30, 10), lambda p: ma.burning(p, (), 100, (0, 0, 800, 400)), lambda p: ma.burning(p, (120,), 100, (0, 0, 800, 400)),
    lambda p: ma.burning(p, (1, 2), 0, (0, 0, 800, 400)), lambda p: ma.burning(p, (1, 2), 5, (0, 0, 200, 400)), lambda p: ma.flames(p, (1, 20), (0, 0, 800, 500)), lambda p: ma.flames(p, (0, 2), (0, 0, 800, 500)), lambda p: ma.flames(p, (1, 2), (0, 0, 100, 500)),
    lambda p: ma.tray(p, 121, 0, (0, 0, 1200, 600), 30), lambda p: ma.tray(p, 5, 6, (0, 0, 1200, 600), 5), lambda p: ma.tray(p, 60, 0, (0, 0, 300, 600), 60), lambda p: ma.relay(p, (0.5,), (0, 0, 800, 400)), lambda p: ma.relay(p, (0.5, 0.95), (0, 0, 800, 400)), lambda p: ma.relay(p, (0.5, 0.2), (0, 0, 800, 100)),
])
def test_impossible_matches_are_explained(draw) -> None:
    with pytest.raises(ma.MatchError, match=r"[\u4e00-\u9fff]"):
        draw(Print())


# ---------------------------------------------------------------- materials


def test_materials_name_every_number_and_mark_one() -> None:
    words = list(ET.fromstring(_render(material="burnt", unit="%", focus=2, items=_items(35, 80))).iter("text"))
    assert [w.text for w in words] == ["第1个", "35%", "第2个", "80%"]
    assert [w.get("fill") for w in words[1::2]] == [STYLE["palette"][c] for c in ("text", "accent")]
    words = list(ET.fromstring(_render(material="kindle", focus=3, steps=["写下来", "算一算", "试一天"])).iter("text"))
    assert [w.text for w in words] == ["写下来", "算一算", "试一天"]
    assert words[2].get("fill") == STYLE["palette"]["accent"]


def test_materials_hand_on_their_numbers(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = []
    monkeypatch.setattr(ma, "tray", lambda p, count, used, *a, **k: seen.append((count, used, k["lit"])))
    _render(material="matchbox", count=30, used=12)
    _render(material="matchbox", count=7)
    assert seen == [(30, 12, True), (7, 0, False)]


@pytest.mark.parametrize("raw", [
    {"material": "burnt"}, {"material": "burnt", "items": []}, {"material": "burnt", "items": _items(1, 2, 3, 4, 5, 6, 7)}, {"material": "burnt", "items": _items(120)}, {"material": "burnt", "items": _items(2), "focus": 2}, {"material": "burnt", "items": _items(2), "total": "x"}, {"material": "burnt", "items": _items(2, 3), "box": [0, 0, 300, 300]},
    {"material": "matchbox"}, {"material": "matchbox", "count": 0}, {"material": "matchbox", "count": 61}, {"material": "matchbox", "count": True}, {"material": "matchbox", "count": 5, "used": 6}, {"material": "matchbox", "count": 50, "box": [0, 0, 230, 160]},
    {"material": "kindle"}, {"material": "kindle", "steps": ["一"]}, {"material": "kindle", "steps": ["一", " "]}, {"material": "kindle", "steps": ["一", "二"], "focus": 3}, {"material": "kindle", "steps": ["很长很长很长很长很长的一步"] * 5}, {"material": "kindle", "steps": ["一", "二"], "box": [0, 0, 600, 200]},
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
        if e.get("fill") in {ma.FIRE_MID}:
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
    board = {"deck": "matchstick", "canvas": "ppt169", "language": "zh-CN", "motion_language": STYLE["motion_language"], "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["擦一下", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help", "Internationalization Responsibilities Characteristics Telecommunications Misunderstandings Counterrevolutionary"])
def test_cover_titles_are_whole_and_stay_in_their_place(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_matchstick_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 520 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors[g]) >= 4.5 for c in ("text", "muted", "accent") for g in ("bg", "surface"))
    assert contrast(ma.CREAM, ma.NIGHT) >= 7 and contrast(ma.FIRE_MID, ma.NIGHT) >= 7
    assert contrast(ma.INK, ma.DAY) >= 7


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一个好点子怎么来的", "周末的头脑风暴", "新品上市倒计时", "三次试错之后的复盘", "How to ignite a small team"])
def test_recommended_for_its_own_topics(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "matchstick"


def test_does_not_push_others_aside() -> None:
    assert "matchstick" in style_registry.flagships()
    for topic, first in (("森林与湿地的一年", "qinglv"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("一栋老楼的用电账本", "cutaway"), ("办事大厅的流程优化", "metro"), ("出海第一年的风浪", "surge"), ("一个午间游泳班的八个星期", "pool")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "matchstick" not in _rank(**facts)[:5]
