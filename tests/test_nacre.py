"""M22: the nacre style: one piece of shell is one, and it shines as far as it has been polished."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import house_shapes as hs
import nacre_shapes as na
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
PAGES = REFERENCES / "exemplars/nacre"
CASE = ROOT / "evals/m14/nacre/essay/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/nacre.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


# ---------------------------------------------------------------- shapes


def test_light_turns_once_and_comes_back() -> None:
    assert na.hue(0) == na.hue(1) == na.hue(-1) == na.SHELL[0]
    assert len({na.hue(i / 200) for i in range(200)}) == 16


def test_a_piece_is_two_close_tones() -> None:
    ink = na.Inlay()
    ink.shell([(0, 0), (40, 0), (40, 20), (0, 20)], 0.3)
    assert ink.pieces == 1 and len(ink.shapes) == 2 and len({c for c, _ in ink.shapes}) == 2
    assert sum(abs(hs.area(p)) for _, p in ink.shapes) == pytest.approx(800)


@pytest.mark.parametrize(("draw", "count"), [
    (lambda s: na.medallion(s, 0, 0, 300, [(31, False), (9, True)]), 40), (lambda s: na.medallion(s, 0, 0, 200, [(6, True)]), 6),
    (lambda s: na.butterfly(s, 0, 0, 1, 24), 96), (lambda s: na.plume(s, 0, 0, 1), 286), (lambda s: na.plume(s, 0, 0, 1, pieces=200), 200),
    (lambda s: na.tesserae(s, (0, 0, 880, 560), 1200, 12), 1200), (lambda s: na.tesserae(s, (0, 0, 400, 400), 7), 7),
])
def test_as_many_pieces_as_asked(draw, count: int) -> None:
    ink = na.Inlay()
    draw(ink)
    assert ink.pieces == count


@pytest.mark.parametrize("lit", [0, 1, 24, 95, 96])
def test_a_butterfly_shines_as_far_as_it_was_polished(lit: int) -> None:
    ink = na.Inlay()
    na.butterfly(ink, 0, 0, 1, lit)
    assert sum(c == na.DULL for c, _ in ink.shapes) == 96 - lit


@pytest.mark.parametrize("draw", [
    lambda s: na.medallion(s, 0, 0, 300, [(5, True)]), lambda s: na.medallion(s, 0, 0, 300, [(61, True)]), lambda s: na.medallion(s, 0, 0, 300, [(10, True), (0, False)]),
    lambda s: na.butterfly(s, 0, 0, 1, 97), lambda s: na.plume(s, 0, 0, 1, pieces=287), lambda s: na.plume(s, 0, 0, 1, pieces=100),
    lambda s: na.tesserae(s, (0, 0, 800, 500), 1501), lambda s: na.tesserae(s, (0, 0, 800, 500), 5, 6), lambda s: na.tesserae(s, (0, 0, 80, 50), 900), lambda s: na.casket(s, 0, 0, 200, 200, 4),
])
def test_impossible_inlays_are_explained(draw) -> None:
    with pytest.raises(na.NacreError, match=r"[\u4e00-\u9fff]"):
        draw(na.Inlay())


def test_side_by_side_shapes_join_even_when_their_boxes_touch() -> None:
    def zigzag(scene: hs.Scene) -> None:
        for i in range(6):
            scene.fill([(i * 10, 0), (i * 10 + 14, 30), (i * 10 + 4, 30), (i * 10 - 10, 0)], hs.RED if i % 2 else hs.BLUE)

    plain, flat = hs.Scene(), hs.Scene()
    zigzag(plain)
    with flat.side_by_side():
        zigzag(flat)
    assert len(plain.paths()) > 2 == len(flat.paths())
    flat.fill([(0, 0), (60, 0), (60, 30), (0, 30)], hs.GREEN)
    flat.fill([(0, 0), (6, 0), (6, 6), (0, 6)], hs.RED)  # what comes later still lies on top
    assert len(flat.paths()) == 4


# ---------------------------------------------------------------- materials


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [600, 40, 620, 600], **raw}, STYLE)


def _words(svg: str) -> list[ET.Element]:
    return list(ET.fromstring(svg).iter("text"))


@pytest.mark.parametrize("values", [[31, 9], [9, 4, 3, 5], [1, 1, 1, 1, 1, 1], [57, 1, 1, 1]])
def test_names_around_the_lid_are_whole_and_apart(values: list[int]) -> None:
    items = [{"name": f"组{i}", "value": v} for i, v in enumerate(values)]
    words = _words(_render(material="lid", unit="天", focus="组1", items=items))
    assert [w.text for w in words] == [f"组{i} {v} 天" for i, v in enumerate(values)]
    boxes = []
    for w in words:
        size, x, y = (float(w.get(k)) for k in ("font-size", "x", "y"))
        wide = text_width(w.text, size, bold=True)
        left = x - wide if w.get("text-anchor") == "end" else x
        assert 600 <= left and left + wide <= 1220 and 40 <= y - size * 0.8 and y <= 640
        boxes.append((left, y, wide, size))
    assert all(abs(a[1] - b[1]) >= a[3] * 1.2 or a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] for i, a in enumerate(boxes) for b in boxes[:i])
    assert sum(w.get("fill") == STYLE["palette"]["accent"] for w in words) == 1


def test_polish_says_the_share_it_shows() -> None:
    words = _words(_render(material="polish", items=[{"name": "三月", "value": 25}, {"name": "六月", "value": 100}]))
    assert [w.text for w in words] == ["25%", "三月", "100%", "六月"]


@pytest.mark.parametrize("raw", [
    {"material": "lid"}, {"material": "lid", "items": [{"name": "一", "value": 3}]}, {"material": "lid", "items": [{"name": "一", "value": 7.5}]}, {"material": "lid", "items": [{"name": "一", "value": 9}], "focus": "二"},
    {"material": "lid", "items": [{"name": "一", "value": 9}], "box": [0, 0, 200, 200]}, {"material": "polish"}, {"material": "polish", "items": [{"name": "一", "value": 101}]},
    {"material": "polish", "items": [{"name": "一", "value": 10}], "box": [0, 0, 120, 120]}, {"material": "tesserae"}, {"material": "tesserae", "count": 0}, {"material": "tesserae", "count": 2.5}, {"material": "tesserae", "count": True},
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
    assert len(source.encode()) <= 680_000
    assert sum(e.tag.removeprefix(SVG) in {"path", "rect", "circle"} for e in root.iter()) <= 400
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
    board = {"deck": "nacre", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一只漆盒，等了四十天", "声屿 Aria", "急诊分诊", "一只腕表，十四个月", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help Early"])
def test_cover_titles_are_whole_and_clear_of_the_shell(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_nacre_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) < 510 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_on_lacquer() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], ground) >= 4.5 for c in ("text", "muted", "accent") for ground in (colors["bg"], colors["surface"]))
    assert contrast(na.CREAM, na.CINNABAR) >= 7 and contrast(na.PALE_GOLD, na.CINNABAR) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一只漆盒的四十天", "珠宝工坊的一年", "一只腕表怎样做成", "高级定制的一千个小时"])
def test_recommended_for_slow_fine_work(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "nacre"


def test_does_not_push_others_aside() -> None:
    assert style_registry.flagships()[35] == "nacre"
    for topic, first in (("一窑青花瓷", "porcelain"), ("青溪竹纸：一门手艺的一百天", "ink-space"), ("森林与湿地的一年", "qinglv"), ("一栋老楼的用电账本", "cutaway"), ("预算构成与募资进度", "glass")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "tech-talk", "topic": "数据清洗与打磨"}):
        assert "nacre" not in _rank(**facts)[:5]
