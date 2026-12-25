"""M20: the guilloche style: everything is fine line, and where threads are woven their number is the number."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import engrave_shapes as es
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
PAGES = REFERENCES / "exemplars/guilloche"
CASE = ROOT / "evals/m14/guilloche/case-study/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/guilloche.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"
BOX = (100.0, 100.0, 1000.0, 400.0)
YEARS = [{"name": f"第 {i + 1} 年", "value": v} for i, v in enumerate((3, 6, 9, 12, 26, 41))]


# ---------------------------------------------------------------- shapes


def test_a_woven_band_has_as_many_threads_as_the_value() -> None:
    values = [3, 6, 9, 12, 26, 41]
    late, first = es.weave(values, BOX, 3)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg"><g id="weave-diagram"><path d="{late}" fill="none" stroke="#000"/><path d="{first}" fill="none" stroke="#000"/></g></svg>'
    edges = [es.weave_edge(values, BOX, i) for i in range(len(values))]
    assert [es.threads(svg, max(BOX[0] + 1, min(BOX[0] + BOX[2] - 1, x))) for x, _, _ in edges] == values
    assert first.count("M") == 3
    widths = [bottom - top for _, top, bottom in edges]
    assert all(w / widths[-1] == pytest.approx(v / 41, abs=0.01) for w, v in zip(widths, values))


@pytest.mark.parametrize("values", [[1, 2], [3, 2, 5], [1, 2, 81], [0, 1, 2], [1.5, 2, 3], list(range(1, 27))])
def test_impossible_threads_are_explained(values: list) -> None:
    with pytest.raises(es.EngraveError, match=r"[\u4e00-\u9fff]"):
        es.weave(values, BOX)


def test_a_rosette_stays_inside_its_ring() -> None:
    d = es.rosette(400, 300, 60, 25, 12, 6)
    assert d.count("M") == 6
    ends = [tuple(map(float, q)) for q in re.findall(r"(-?[\d.]+) (-?[\d.]+)(?=C|Z|M|$)", d)]
    assert ends and all(math.hypot(x - 400, y - 300) <= 86 for x, y in ends)
    for bad in ((400, 300, 60, 25, 2, 6), (400, 300, 60, 25, 12, 30)):
        with pytest.raises(es.EngraveError):
            es.rosette(*bad)


def test_solids_are_two_paths_and_never_too_dense() -> None:
    jar = es.profile([(0, 60), (80, 90), (160, 50)])
    drawings = [es.lathe(300, 500, jar), es.tube([(0, 0), (40, -40), (90, -40), (120, 0)], lambda t: 10, 12), es.block(300, 500, 100, 100, 90)]
    for outline, lines in drawings:
        assert outline.startswith("M") and outline.endswith("Z") and lines.count("M") > 5 and "nan" not in outline + lines
    with pytest.raises(es.EngraveError):
        es.lathe(300, 500, jar, step=2.0, bold=2.1)
    assert es.sea(300, 700).count("M") > 20


def test_threads_from_the_command_line(capsys: pytest.CaptureFixture[str]) -> None:
    assert es.main(["threads", str(PAGES / "data-spotlight.svg"), "96", "401.5", "808.7", "1215"]) == 0
    assert [int(q) for q in re.findall(r"(\d+) 根", capsys.readouterr().out)] == [3, 12, 26, 41]
    assert es.main([]) == 2


# ---------------------------------------------------------------- materials


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render({"id": "texture-diagram", "box": [320, 90, 860, 560], **raw}, STYLE))


def _strokes(root: ET.Element, color: str) -> list[ET.Element]:
    return [p for p in root.iter("path") if p.get("stroke") == color]


def test_weave_says_its_numbers_and_marks_the_first_threads() -> None:
    group = _render(material="weave", items=YEARS, unit="位", focus=3)
    texts = {"".join(t.itertext()) for t in group.iter("text")}
    assert {"3 位", "41 位", "第 1 年", "第 6 年"} <= texts
    assert _strokes(group, STYLE["palette"]["accent"])[0].get("d").count("M") == 3


@pytest.mark.parametrize("missing, which", [(3, [18, 47, 48]), (0, None), (7, None), (60, None)])
def test_every_stamp_came_or_is_an_empty_ring(missing: int, which: list | None) -> None:
    group = _render(material="stamps", count=60, missing=missing, **({"which": which} if which else {}))
    came = sum(p.get("d").count("M") for p in _strokes(group, STYLE["palette"]["text"]))
    gone = sum(p.get("d").count("M") for p in _strokes(group, STYLE["palette"]["accent"]))
    assert came == (60 - missing) * 4 and gone == missing


@pytest.mark.parametrize("raw", [
    {"material": "weave"}, {"material": "weave", "items": YEARS[:2]}, {"material": "weave", "items": YEARS[::-1]},
    {"material": "weave", "items": [{"name": "甲", "value": 1}, {"name": "乙", "value": 2}, {"name": "丙", "value": 500}]},
    {"material": "weave", "items": YEARS, "show": [9]}, {"material": "weave", "items": YEARS, "show": [0, 1, 2, 3, 4, 5], "box": [0, 0, 300, 400]},
    {"material": "weave", "items": YEARS, "box": [0, 0, 800, 120]},
    {"material": "stamps"}, {"material": "stamps", "count": 10, "missing": 11}, {"material": "stamps", "count": 10, "missing": 2, "which": [1]},
    {"material": "stamps", "count": 10, "missing": 1, "which": [11]}, {"material": "stamps", "count": 500}, {"material": "stamps", "count": 120, "box": [0, 0, 200, 200]},
])
def test_impossible_engraving_is_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match=r"[\u4e00-\u9fff]"):
        _render(**raw)


# ---------------------------------------------------------------- exemplars and the case


def test_exemplars_are_complete_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")


@pytest.mark.parametrize("page", [*PAGES.glob("*.svg"), *CASE.glob("*.svg")], ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_pages_are_line_only_and_can_be_projected(page: Path) -> None:
    source = page.read_text("utf-8")
    root = ET.fromstring(source)
    assert len(source.encode()) <= 900_000
    assert sum(e.tag.removeprefix(SVG) in {"path", "rect", "circle"} for e in root.iter()) <= 60
    assert not any(e.tag.removeprefix(SVG) in {"filter", "image", "radialGradient"} for e in root.iter())
    assert all(float(e.get("stroke-width")) >= 0.9 for e in root.iter() if e.get("stroke") and e.get("stroke") != "none")
    assert all(float(t.get("font-size")) >= 22 for t in root.iter(f"{SVG}text"))


def _group(page: Path, name: str) -> list[ET.Element]:
    return list(next(g for g in ET.fromstring(page.read_text("utf-8")).iter(f"{SVG}g") if g.get("id") == name).iter(f"{SVG}path"))


def test_counted_pages_hold_as_many_marks_as_they_say() -> None:
    red = STYLE["palette"]["accent"]
    assert sum(p.get("d").count("M") for p in _group(PAGES / "big-kpi.svg", "stamps-diagram") if p.get("stroke") == red) == 3
    for page, wrong in (("03_wrong", 12), ("06_right", 1)):
        marks = {p.get("fill"): p.get("d").count("M") for p in _group(CASE / f"{page}.svg", "ticks-diagram")}
        assert marks == {STYLE["palette"]["text"]: 1000 - wrong, red: wrong}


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
    board = {"deck": "guilloche", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一家茶铺的十二年", "声屿 Aria", "急诊分诊", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help Early"])
def test_cover_titles_are_whole_and_clear_of_the_rosette(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_guilloche_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) < 634 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_on_the_paper() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors["bg"]) >= 4.5 for c in ("text", "muted", "accent"))


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["百年老字号的信用", "社区银行的二十年", "保险公司年报", "一家信用社的口碑"])
def test_recommended_for_credit(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "guilloche"


def test_does_not_push_others_aside() -> None:
    assert style_registry.flagships()[31] == "guilloche"
    for topic, first in (("工厂六十周年纪念", "woodcut"), ("老字号传承", "stitch"), ("山村图书馆的一年", "paperlight")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    for facts in ({"purpose": "training", "topic": "安装操作指南"}, {"purpose": "tech-talk", "topic": "数据库架构"}, {"purpose": "keynote", "topic": "独立游戏发布"}):
        assert "guilloche" not in _rank(**facts)[:5]
