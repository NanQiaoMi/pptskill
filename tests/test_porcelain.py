"""M20: the porcelain style: a band of pattern is as high as its number, red is what was mended or came last."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import glaze_shapes as gz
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
PAGES = REFERENCES / "exemplars/porcelain"
CASE = ROOT / "evals/m14/porcelain/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/porcelain.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"
FOLK = [{"name": "太奶奶", "value": 31}, {"name": "奶奶", "value": 38}, {"name": "妈妈", "value": 29}, {"name": "我", "value": 12}]


def _points(d: str) -> list[tuple[float, float]]:
    return [tuple(map(float, p.split())) for p in re.findall(r"-?[\d.]+ -?[\d.]+", d)]


# ---------------------------------------------------------------- shapes


def test_a_band_stays_on_the_vessel() -> None:
    half, ink = gz.profile([(100, 60), (300, 180), (600, 90)]), gz.Ink()
    gz.scroll(ink, gz.wrap(640, half, 300, 470), 470, 120, 3)
    gz.lotus(ink, gz.wrap(640, half, 480, 470), 470, 100, 7)
    for _, parts in ink.layers:
        for x, y in _points("".join(parts)):
            assert abs(x - 640) <= 180 + 4 and 220 <= y <= 560


@pytest.mark.parametrize("count", [1, 12, 110, 400])
def test_the_sea_has_as_many_waves_as_asked(count: int) -> None:
    points, r = gz.sea(count, (100, 100, 700, 500))
    assert len(set(points)) == count
    assert all(100 - 1 <= x - r and x + r <= 801 and 99 <= y - 0.92 * r and y <= 601 for x, y in points)


@pytest.mark.parametrize("count", [0, 401])
def test_impossible_seas_are_explained(count: int) -> None:
    with pytest.raises(gz.GlazeError, match=r"[\u4e00-\u9fff]"):
        gz.sea(count, (0, 0, 700, 500))


def test_a_piece_is_cut_not_masked() -> None:
    ink = gz.Ink()
    ink.fill(gz.flat, [(0, 0), (100, 0), (100, 100), (0, 100)], gz.GLAZE)
    left = gz.piece(ink, [(0, 0), (40, 0), (40, 100), (0, 100)], gz.shift(-10, 5))
    points = _points("".join(left.layers[0][1]))
    assert (min(x for x, _ in points), max(x for x, _ in points), max(y for _, y in points)) == (-10, 30, 105)
    ink.disc(50, 50, 10, gz.BLUE[0])
    with pytest.raises(gz.GlazeError, match="折线"):
        gz.piece(ink, [(0, 0), (40, 0), (40, 100), (0, 100)])


def test_strokes_that_do_not_touch_share_one_shape() -> None:
    ink, square = gz.Ink(), [(0, 0), (10, 0), (10, 10), (0, 10)]
    for x in (0, 40, 80):
        ink.fill(gz.shift(x, 0), square, gz.BLUE[0])
        ink.fill(gz.shift(x + 2, 2), [(a * 0.6, b * 0.6) for a, b in square[::-1]], gz.GLAZE)
    assert [d.count("M") for d in ink.paths()] == [3, 3]
    ink.fill(gz.flat, square, gz.BLUE[0])  # lies on top of the bare glaze, so it may not move below it
    assert [d.count("M") for d in ink.paths()] == [3, 3, 1]


def test_scales_from_the_command_line(capsys: pytest.CaptureFixture[str]) -> None:
    assert gz.main(["scales", str(PAGES / "big-kpi.svg")]) == 0
    assert "110" in capsys.readouterr().out


# ---------------------------------------------------------------- materials


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render({"id": "texture-diagram", "box": [320, 60, 860, 600], **raw}, STYLE))


def test_vase_bands_are_as_high_as_their_values() -> None:
    group = _render(material="vase", items=FOLK, focus="我", unit=" 年")
    names = [t for t in group.iter("text")]
    assert ["".join(t.itertext()).split()[0] for t in names] == [f["name"] for f in FOLK]
    assert [t.get("fill") for t in names] == [STYLE["palette"]["text"]] * 3 + [STYLE["palette"]["accent"]]
    middles = [float(t.get("y")) for t in names]
    unit = [(a - b) / ((p["value"] + q["value"]) / 2) for a, b, p, q in zip(middles, middles[1:], FOLK, FOLK[1:])]
    assert max(unit) == pytest.approx(min(unit), rel=0.02)


def test_sea_marks_the_last_ones() -> None:
    group = _render(material="sea", count=30, last=4)
    marks = {c: sum(p.get("d").count("M") for p in group.iter("path") if p.get("fill") == STYLE["palette"][c]) for c in ("accent", "text")}
    assert marks["accent"] / marks["text"] == pytest.approx(4 / 26)


def test_bowl_shows_red_only_when_mended() -> None:
    accent = STYLE["palette"]["accent"]
    red = lambda staples: sum(p.get("d").count("M") for p in _render(material="bowl", staples=staples).iter("path") if p.get("fill") == accent)  # noqa: E731
    one = red([1])
    assert (red([]), red([4, 3, 4])) == (0, 11 * one) and one > 0


@pytest.mark.parametrize("raw", [
    {"material": "vase"}, {"material": "vase", "items": []}, {"material": "vase", "items": [*FOLK, *FOLK[:2]]}, {"material": "vase", "items": FOLK, "focus": "舅舅"},
    {"material": "vase", "items": FOLK, "box": [0, 0, 300, 200]}, {"material": "vase", "items": [{"name": "甲", "value": 1}, {"name": "乙", "value": 99}]},
    {"material": "sea"}, {"material": "sea", "count": 0}, {"material": "sea", "count": 401}, {"material": "sea", "count": 10, "last": 11}, {"material": "sea", "count": 400, "box": [0, 0, 200, 200]},
    {"material": "bowl", "staples": [1, 1, 1, 1]}, {"material": "bowl", "staples": [7]}, {"material": "bowl", "staples": 3}, {"material": "bowl", "box": [0, 0, 200, 100]},
])
def test_impossible_vessels_are_explained(raw: dict) -> None:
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
    assert len(source.encode()) <= 900_000
    assert sum(e.tag.removeprefix(SVG) in {"path", "rect", "circle"} for e in root.iter()) <= 120
    assert not any(e.tag.removeprefix(SVG) in {"filter", "image", "clipPath", "radialGradient", "linearGradient"} for e in root.iter())
    assert all(float(t.get("font-size")) >= 22 for t in root.iter(f"{SVG}text"))


def test_counted_pages_hold_as_many_waves_as_they_say() -> None:
    assert sum(gz.count((PAGES / "big-kpi.svg").read_text("utf-8")).values()) == 110
    assert sum(gz.count((CASE / "02_drop.svg").read_text("utf-8")).values()) == 100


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
    board = {"deck": "porcelain", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一家茶铺的十二年", "声屿 Aria", "急诊分诊", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help Early"])
def test_cover_titles_are_whole_and_clear_of_the_plate(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_porcelain_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) < 968 - 440 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_on_the_glaze() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], ground) >= 4.5 for c in ("text", "muted", "accent") for ground in (colors["bg"], gz.GLAZE))


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一窑青花瓷", "文物修复师的一年", "一个家族的一百年", "四代人的一只碗"])
def test_recommended_for_vessels_and_families(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "porcelain"


def test_does_not_push_others_aside() -> None:
    assert style_registry.flagships()[33] == "porcelain"
    for topic, first in (("老字号传承", "stitch"), ("青溪竹纸：一门手艺的一百天", "ink-space"), ("工厂六十周年纪念", "woodcut"), ("百年老字号的信用", "guilloche"), ("观星社的一年", "starchart")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "training", "topic": "安装操作指南"}, {"purpose": "tech-talk", "topic": "数据库架构"}, {"purpose": "exec-report", "topic": "季度经营复盘"}):
        assert "porcelain" not in _rank(**facts)[:5]
