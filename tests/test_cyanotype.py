"""M23: the cyanotype style: what was covered stays white, and the longer in the sun the deeper the blue."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import cyanotype_shapes as cy
import deck_lint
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
PAGES = REFERENCES / "exemplars/cyanotype"
CASE = ROOT / "evals/m14/cyanotype/case-study/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/cyanotype.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _bounds(paper: cy.Print) -> tuple[float, float, float, float]:
    points = [p for _, shapes in paper.layers for q in shapes for p in q]
    return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("kind", cy.KINDS)
@pytest.mark.parametrize("fine", [False, True])
def test_a_shadow_is_exactly_as_high_as_asked(kind: str, fine: bool) -> None:
    for high, flip in ((60, False), (430, True)):
        paper = cy.Print()
        said = cy.lay(paper, kind, 500, 600, high, fine=fine, flip=flip)
        assert _bounds(paper) == pytest.approx(said)
        assert said[3] == pytest.approx(600) and said[3] - said[1] == pytest.approx(high)
        assert (said[0] + said[2]) / 2 == pytest.approx(500) and said[2] - said[0] == pytest.approx(cy.width(kind, high, fine=fine))


def test_nothing_leaves_the_paper() -> None:
    box = (100, 100, 400, 300)
    paper = cy.Print()
    cy.lay(paper, "fern", 300, 520, 640, box=box)
    cy.coat(paper, box)
    x0, y0, x1, y1 = _bounds(paper)
    assert x0 >= 99.5 and y0 >= 98 and x1 <= 500.5 and y1 <= 402
    with pytest.raises(cy.CyanotypeError, match="纸外面"):
        cy.lay(cy.Print(), "key", 900, 90, 60, box=box)


@pytest.mark.parametrize(("w", "h", "rag"), [(1240, 680, 18), (270, 300, 9), (190, 238, 7)])
def test_the_blue_stays_in_its_box(w: float, h: float, rag: float) -> None:
    for seed in range(12):
        paper = cy.Print()
        cy.coat(paper, (50, 60, w, h), seed=seed, rag=rag)
        x0, y0, x1, y1 = _bounds(paper)
        assert x0 >= 49.8 and y0 >= 58 and x1 <= 50.2 + w and y1 <= 62 + h and len(paper.paths()) == 1


@pytest.mark.parametrize("times", [(2, 4, 8, 16), (10, 6), (5, 5, 5), (16, 1, 3)])
def test_a_strip_is_as_wide_as_its_time_and_as_blue(times: tuple[float, ...]) -> None:
    paper = cy.Print()
    strips = cy.exposure(paper, times, (60, 262, 1160, 330))
    assert [w / strips[0][2] for *_, w, _ in strips] == pytest.approx([t / times[0] for t in times])
    assert strips[-1][0] + strips[-1][2] == pytest.approx(1220)
    x0, y0, x1, y1 = _bounds(paper)
    assert x0 >= 59.9 and y0 >= 261.9 and x1 <= 1220.7 and y1 <= 592.1


def test_the_blue_deepens_with_time() -> None:
    seen = [contrast(cy.WHITE, cy.blue(v)) for v in (0, 0.125, 0.25, 0.4, 0.5, 0.75, 1)]
    assert seen == sorted(seen) and cy.blue(1) == cy.DEEP and cy.blue(0) == cy.PALE


def test_what_was_not_pressed_flat_is_never_white() -> None:
    paper = cy.Print()
    cy.loose(paper, "umbel", 300, 500, 400)
    colors = [color for color, _ in paper.layers]
    assert len(colors) == 3 and all(contrast(c, cy.DEEP) < contrast(cy.WHITE, cy.DEEP) * 0.55 for c in colors)


def test_things_apart_are_one_shape_for_each_colour() -> None:
    paper = cy.Print()
    with paper.apart():
        for i, kind in enumerate(cy.KINDS):
            cy.lay(paper, kind, 200 * i, 0, 100)
    assert [c for c, _ in paper.layers] == [cy.between(cy.DEEP, cy.WHITE, 0.5), cy.WHITE, cy.between(cy.DEEP, cy.WHITE, 0.3)]


@pytest.mark.parametrize("draw", [
    lambda p: cy.lay(p, "whale", 0, 0, 100), lambda p: cy.lay(p, "key", 0, 0, 0), lambda p: cy.coat(p, (0, 0, 60, 300)), lambda p: cy.blue(1.2),
    lambda p: cy.exposure(p, (3,), (0, 0, 500, 200)), lambda p: cy.exposure(p, (3, 0), (0, 0, 500, 200)),
])
def test_impossible_prints_are_explained(draw) -> None:
    with pytest.raises(cy.CyanotypeError, match=r"[\u4e00-\u9fff]"):
        draw(cy.Print())


# ---------------------------------------------------------------- materials


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [40, 40, 1200, 620], **raw}, STYLE)


def _words(svg: str) -> list[ET.Element]:
    return list(ET.fromstring(svg).iter("text"))


def _items(*values: float, **more) -> list[dict]:
    return [{"name": f"第{i}月", "value": v, **more} for i, v in enumerate(values, 1)]


def test_exposure_writes_every_strip_under_itself() -> None:
    words = _words(_render(material="exposure", unit="周", items=_items(6, 10)))
    assert [w.text for w in words] == ["6 周", "第1月", "10 周", "第2月"]
    assert float(words[0].get("x")) == pytest.approx(40 + 1200 * 3 / 16) and float(words[2].get("x")) == pytest.approx(40 + 1200 * 11 / 16)


@pytest.mark.parametrize("values", [(12, 26, 41, 58), (85, 132), (5, 5, 5, 5, 5), (9, 1.2)])
@pytest.mark.parametrize("kind", ["fern", "bulb", "shirt"])
def test_fronds_share_one_scale(values: tuple[float, ...], kind: str, monkeypatch: pytest.MonkeyPatch) -> None:
    seen, lay = [], cy.lay
    monkeypatch.setattr(cy, "lay", lambda p, k, x, floor, high, *a, **more: seen.append((k, floor, high, lay(p, k, x, floor, high, *a, **more))))
    words = _words(_render(material="fronds", items=_items(*values), **{"as": kind}))
    assert [h / seen[0][2] for _, _, h, _ in seen] == pytest.approx([v / values[0] for v in values])
    assert len({floor for _, floor, _, _ in seen}) == 1 and {k for k, *_ in seen} == {kind}
    boxes = [b for *_, b in seen]
    assert all(a[2] < b[0] for a, b in zip(boxes, boxes[1:])) and boxes[0][0] >= 60 and boxes[-1][2] <= 1220 and min(b[1] for b in boxes) >= 40
    assert [w.text for w in words[1::2]] == [f"第{i}月" for i in range(1, len(values) + 1)]


@pytest.mark.parametrize(("count", "done"), [(1, 1), (6, 2), (36, 30), (31, 0), (60, 60)])
def test_as_many_shadows_as_asked(count: int, done: int, monkeypatch: pytest.MonkeyPatch) -> None:
    seen, lay = [], cy.lay
    monkeypatch.setattr(cy, "lay", lambda p, k, x, floor, high, color, **more: seen.append((color, lay(p, k, x, floor, high, color, **more))))
    _render(material="pressed", count=count, done=done)
    assert [c for c, _ in seen] == [cy.WHITE] * done + [cy.MIDDLE] * (count - done)
    boxes = [b for _, b in seen]
    assert min(b[0] for b in boxes) >= 52 and max(b[2] for b in boxes) <= 1228 and min(b[1] for b in boxes) >= 40 and max(b[3] for b in boxes) <= 660
    assert all(a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1] for i, a in enumerate(boxes) for b in boxes[:i])


@pytest.mark.parametrize("raw", [
    {"material": "exposure"}, {"material": "exposure", "items": _items(3)}, {"material": "exposure", "items": _items(3, 0)}, {"material": "exposure", "items": _items(1, 99)}, {"material": "exposure", "items": _items(3, 2), "box": [0, 0, 300, 160]},
    {"material": "fronds"}, {"material": "fronds", "items": _items(3)}, {"material": "fronds", "items": _items(99, 1)}, {"material": "fronds", "items": _items(1, 0)}, {"material": "fronds", "items": _items(1, 1, 1, 1, 1, 1)},
    {"material": "fronds", "items": _items(3, 2), "box": [0, 0, 260, 200]}, {"material": "fronds", "items": _items(3, 2), "as": "whale"},
    {"material": "pressed"}, {"material": "pressed", "count": 0}, {"material": "pressed", "count": 61}, {"material": "pressed", "count": True}, {"material": "pressed", "count": 5, "done": 6}, {"material": "pressed", "count": 60, "box": [0, 0, 200, 130]}, {"material": "pressed", "count": 6, "as": "whale"},
])
def test_impossible_materials_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match=r"[\u4e00-\u9fff]"):
        _render(**raw)


# ---------------------------------------------------------------- exemplars and the case


@pytest.mark.parametrize("page", [*PAGES.glob("*.svg"), *CASE.glob("*.svg")], ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_there_is_only_blue_and_white(page: Path) -> None:
    for color in set(re.findall(r'fill="#([0-9A-Fa-f]{6})"', page.read_text("utf-8"))):
        r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
        assert b >= g >= r or min(r, g, b) > 220, color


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
    board = {"deck": "cyanotype", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["晒足一下午", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help"])
def test_cover_titles_are_whole_and_clear_of_the_shadows(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_cyanotype_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 640 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_on_paper_and_on_blue() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors["bg"]) >= 4.5 for c in ("text", "muted", "accent"))
    assert contrast(colors["text"], colors["surface"]) >= 7 and contrast(cy.WHITE, cy.DEEP) >= 7 and contrast(cy.SOFT, cy.DEEP) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一座标本馆的一年", "老照片与城市档案", "山村田野调查的手记", "胶片摄影与暗房入门"])
def test_recommended_for_what_is_kept(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "cyanotype"


def test_does_not_push_others_aside() -> None:
    assert style_registry.flagships()[40] == "cyanotype"
    for topic, first in (("旧书装帧铺的一年", "marble"), ("一窑青花瓷", "porcelain"), ("一栋老楼的用电账本", "cutaway"), ("九个人的分工与协作", "tenon"), ("一家皮影剧团的头三年", "puppet"), ("森林与湿地的一年", "qinglv")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "cyanotype" not in _rank(**facts)[:5]
