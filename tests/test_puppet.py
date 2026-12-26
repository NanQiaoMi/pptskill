"""M23: the puppet style: a character is as tall as its number, and colour comes with the lamp."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import puppet_shapes as pp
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
PAGES = REFERENCES / "exemplars/puppet"
CASE = ROOT / "evals/m14/puppet/essay/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/puppet.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _bounds(shapes: list) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for _, q in shapes for p in q], [p[1] for _, q in shapes for p in q]
    return min(xs), min(ys), max(xs), max(ys)


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("name", pp.CAST)
@pytest.mark.parametrize("flip", [False, True])
def test_a_character_is_exactly_as_tall_as_asked(name: str, flip: bool) -> None:
    for high in (60, 430):
        stage = pp.Stage()
        said = pp.place(stage, name, 500, 600, high, flip=flip)
        assert _bounds(stage.shapes) == pytest.approx(said)
        assert said[3] - said[1] == pytest.approx(high) and said[3] == 600
        assert (said[0] + said[2]) / 2 == pytest.approx(500) and said[2] - said[0] == pytest.approx(pp.width(name, high))


@pytest.mark.parametrize("name", pp.CAST)
def test_only_three_hide_colours_and_the_light(name: str) -> None:
    colors = {c for c, _ in pp.character(name).shapes}
    assert colors - {pp.LINE, pp.HOLE, pp.GLOW, pp.WOOD, pp.ROD, "#C9402E", "#E7A765", "#4A2A1C", "#DE5A2E"} <= {pp.RED, pp.GREEN, pp.YELLOW}


def test_colour_comes_with_the_lamp() -> None:
    def spread(lamp: float) -> float:
        stage = pp.Stage()
        pp.place(stage, "general", 300, 600, 400, lamp=lamp)
        return max(contrast(c, pp.NIGHT) for c, _ in stage.shapes)

    seen = [spread(v) for v in (0, 0.3, 0.6, 1)]
    assert seen == sorted(seen) and seen[0] < 1.6 and seen[-1] > 8


@pytest.mark.parametrize("name", pp.CAST)
def test_joining_shapes_changes_nothing_that_can_be_seen(name: str) -> None:
    """Whatever really lies on a piece of another colour is still painted after it."""
    stage = pp.Stage()
    pp.place(stage, name, 400, 600, 400)
    svg = "\n".join(stage.paths())
    drawn = {c: svg.index(f'fill="{c}"') for c, _ in stage.shapes}
    assert svg.count("Z") + svg.count("z") == len(stage.shapes) and drawn
    assert len(stage.paths()) <= 60 and all(pp._on_top(name, i, i) for i in range(3))


@pytest.mark.parametrize(("count", "box"), [(1, (0, 0, 100, 100)), (61, (10, 20, 420, 330)), (1200, (60, 256, 1160, 388)), (1500, (0, 0, 1280, 700))])
def test_one_head_is_one_person(count: int, box: tuple[float, float, float, float]) -> None:
    stage = pp.Stage()
    pp.audience(stage, count, box)
    assert len(stage.shapes) == 2 * count and len(stage.paths()) == 1
    x0, y0, x1, y1 = _bounds(stage.shapes)
    assert x0 >= box[0] and y0 >= box[1] and x1 <= box[0] + box[2] and y1 <= box[1] + box[3]


@pytest.mark.parametrize("count", [18, 24, 320, 1200])
def test_rows_are_full_when_they_can_be(count: int) -> None:
    assert count % pp.rows_of(count, 1160, 500)[1] == 0


@pytest.mark.parametrize("draw", [
    lambda s: pp.place(s, "dragon", 0, 0, 100), lambda s: pp.place(s, "hen", 0, 0, 0), lambda s: pp.place(s, "hen", 0, 0, 100, lamp=2),
    lambda s: pp.audience(s, 0, (0, 0, 500, 500)), lambda s: pp.audience(s, 1501, (0, 0, 1280, 720)), lambda s: pp.audience(s, 1200, (0, 0, 200, 100)),
])
def test_impossible_scenes_are_explained(draw) -> None:
    with pytest.raises(pp.PuppetError, match=r"[\u4e00-\u9fff]"):
        draw(pp.Stage())


# ---------------------------------------------------------------- materials


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [40, 40, 1200, 620], **raw}, STYLE)


def _words(svg: str) -> list[ET.Element]:
    return list(ET.fromstring(svg).iter("text"))


def _items(*values: float, **more) -> list[dict]:
    return [{"name": f"第{i}年", "value": v, **more} for i, v in enumerate(values, 1)]


@pytest.mark.parametrize("values", [(1200, 3400, 8600), (31, 82), (3, 5, 9, 12), (9, 1), (5, 5, 5)])
def test_a_troupe_shares_one_scale(values: tuple[float, ...], monkeypatch: pytest.MonkeyPatch) -> None:
    seen, place = [], pp.place
    monkeypatch.setattr(pp, "place", lambda s, name, x, floor, high, **k: (seen.append((name, floor, high)), place(s, name, x, floor, high, **k), boxes.append(place(pp.Stage(), name, x, floor, high)))[1])
    boxes: list = []
    words = _words(_render(material="troupe", unit="人", focus="第1年", items=_items(*values)))
    assert [h / seen[0][2] for _, _, h in seen] == pytest.approx([v / values[0] for v in values])
    assert len({floor for _, floor, _ in seen}) == 1 and len({name for name, _, _ in seen}) == len(values)
    assert all(a[2] < b[0] for a, b in zip(boxes, boxes[1:])) and boxes[0][0] >= 40 and boxes[-1][2] <= 1240 and min(b[1] for b in boxes) >= 40
    assert [w.text for w in words] == [t for i, v in enumerate(values, 1) for t in (f"{v:,} 人", f"第{i}年")]
    assert [w.get("fill") for w in words].count(STYLE["palette"]["accent"]) == 1


def test_a_character_can_be_chosen(monkeypatch: pytest.MonkeyPatch) -> None:
    seen, place = [], pp.place
    monkeypatch.setattr(pp, "place", lambda s, name, *a, **k: (seen.append(name), place(s, name, *a, **k))[1])
    _render(material="troupe", items=_items(31, 82, **{"as": "general"}))
    assert seen == ["general", "general"]


@pytest.mark.parametrize(("count", "done"), [(1, 1), (7, 3), (18, 16), (40, 0), (31, 31)])
def test_as_many_lanterns_as_asked(count: int, done: int, monkeypatch: pytest.MonkeyPatch) -> None:
    seen, draw = [], pp.lantern
    monkeypatch.setattr(pp, "lantern", lambda s, x, y, r, *, lit: (seen.append((x, y, r, lit)), draw(s, x, y, r, lit=lit)))
    _render(material="lanterns", count=count, done=done)
    assert [lit for *_, lit in seen] == [True] * done + [False] * (count - done)
    assert all(x - r * 1.06 >= 40 and x + r * 1.06 <= 1240 and y - r * 1.55 >= 39.9 and y + r * 1.72 <= 660.1 for x, y, r, _ in seen)


@pytest.mark.parametrize("raw", [
    {"material": "troupe"}, {"material": "troupe", "items": _items(3)}, {"material": "troupe", "items": _items(3, 0)}, {"material": "troupe", "items": _items(99, 1)}, {"material": "troupe", "items": _items(1, 1, 1, 1, 1)},
    {"material": "troupe", "items": _items(3, 2), "box": [0, 0, 300, 160]}, {"material": "troupe", "items": _items(3, 2, **{"as": "dragon"})},
    {"material": "lanterns"}, {"material": "lanterns", "count": 0}, {"material": "lanterns", "count": 41}, {"material": "lanterns", "count": True}, {"material": "lanterns", "count": 5, "done": 6}, {"material": "lanterns", "count": 40, "box": [0, 0, 200, 120]},
    {"material": "audience"}, {"material": "audience", "count": 0}, {"material": "audience", "count": 1501}, {"material": "audience", "count": 2.5}, {"material": "audience", "count": 900, "box": [0, 0, 200, 120]},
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
    board = {"deck": "puppet", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["灯一亮，就开场", "声屿 Aria", "急诊分诊", "慢一点的工具", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help"])
def test_cover_titles_are_whole_and_clear_of_the_rooster(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_puppet_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 540 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_on_the_screen_and_in_the_dark() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors["bg"]) >= 4.5 for c in ("text", "muted", "accent"))
    assert all(contrast(colors["text"], light) >= 7 for light in (pp.EDGE, pp.HALO, pp.HOLE, pp.GLOW))
    assert contrast(pp.GLOW, pp.NIGHT) >= 7 and contrast(pp.EDGE, pp.NIGHT) >= 7 and contrast(pp.GLOW, pp.RED) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一家皮影剧团的头三年", "怎样给孩子讲故事", "正月庙会的策划", "幕后英雄走到台前"])
def test_recommended_for_stories_and_the_stage(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "puppet"


def test_does_not_push_others_aside() -> None:
    assert style_registry.flagships()[39] == "puppet"
    for topic, first in (("旧书装帧铺的一年", "marble"), ("一窑青花瓷", "porcelain"), ("一栋老楼的用电账本", "cutaway"), ("珠宝工坊的一年", "nacre"), ("九个人的分工与协作", "tenon"), ("跨部门协作怎么提速", "metro"), ("公司年会与颁奖晚宴", "art-deco")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "puppet" not in _rank(**facts)[:5]
