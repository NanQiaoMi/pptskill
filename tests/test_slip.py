"""M19: the slip style: one thing cut level and pushed apart, the distance is the number."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import chart_kit
import deck_lint
import pytest
import slip_shapes as ss
import style_recommend
import style_registry
import style_samples
import texture_kit
from chart_kit import contrast
from page_visuals import text_width
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/slip"
CASE = ROOT / "evals/m14/slip/case-study/svg_output"
STYLE = style_registry.read_preset("slip")
INK, HOT = "#11171C", "#FF4B1F"
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("name", ss.OBJECTS)
def test_every_strip_moves_by_exactly_its_number(name: str) -> None:
    shapes = ss.move(ss.OBJECTS[name](), 100, 20, 0.6)
    top, bottom = ss.bounds(shapes)[1], min(ss.bounds(shapes)[3], 700)
    cuts = [top + (bottom - top) * i / 4 for i in range(5)]
    push = [0, 48, 120, -30]
    still, moved = ss.cut(shapes, cuts, [0] * 4), ss.cut(shapes, cuts, push)
    assert len(still) == len(moved)
    for (i, role, a), (j, other, b) in zip(still, moved):
        assert (i, role) == (j, other)
        assert min(p[0] for p in b) - min(p[0] for p in a) == pytest.approx(push[i])
    for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
        ys = [y for k, _, points in moved if k == i for _, y in points]
        assert not ys or (min(ys) >= a - 1e-6 and max(ys) <= b + 1e-6)


def test_strips_are_cropped_to_the_page() -> None:
    pieces = ss.cut([("body", ss.rounded(-50, -50, 2000, 2000))], [0, 360, 900], [0, 500])
    assert ss.bounds(pieces) == (0, 0, 1280, 720)


@pytest.mark.parametrize("cuts, push", [([0, 100], [1, 2]), ([0, 100, 90], [0, 0]), ([0, 100, 104], [0, 0])])
def test_impossible_cuts_are_explained(cuts: list, push: list) -> None:
    with pytest.raises(ss.SlipError):
        ss.cut([("body", ss.rounded(0, 0, 50, 50))], cuts, push)


def test_the_step_fits_the_room() -> None:
    assert ss.unit([2, 11, -4], 270) == 24 and ss.unit([0, 0], 100) == 60 and ss.unit([400], 200) == 0.5
    with pytest.raises(ss.SlipError):
        ss.unit([5], 8)


def test_measure_from_the_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    page = tmp_path / "p.svg"
    page.write_text(f'<svg xmlns="http://www.w3.org/2000/svg"><rect id="bg" x="0" y="0" width="9" height="9" fill="#FFFFFF"/><rect x="40" y="10" width="50" height="20" fill="{INK}"/></svg>', "utf-8")
    assert ss.main(["measure", str(page), "20"]) == 0 and "从 40.00px" in capsys.readouterr().out
    assert ss.main(["measure"]) == 2


# ---------------------------------------------------------------- materials


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render({"box": [56, 100, 1168, 560], **raw}, STYLE))


LATE = [{"name": "量尺", "value": -2}, {"name": "选料", "value": 0}, {"name": "排产", "value": 11}, {"name": "安装", "value": 5}]


@pytest.mark.parametrize("thing", texture_kit.SLIP_OBJECTS)
def test_slip_pushes_every_object(thing: str) -> None:
    group = _render(material="offset", object=thing, unit="天", items=LATE)
    texts = ["".join(t.itertext()) for t in group.iter("text")]
    assert "排产 11 天" in texts and "量尺 -2 天" in texts and "1 天推开" in texts
    assert sum(p.get("fill") == HOT for p in group.iter("path")) >= 1
    assert len(list(group.iter())) <= 60


def test_slip_and_its_key_agree() -> None:
    page = '<svg xmlns="http://www.w3.org/2000/svg">' + texture_kit.render({"material": "offset", "box": [56, 100, 1168, 560], "object": "paper", "unit": "天", "items": LATE}, STYLE) + "</svg>"
    key = float(re.search(r"M[\d.]+ [\d.]+h([\d.]+)v8h", page)[1])
    group = _render(material="offset", object="paper", unit="天", items=LATE)
    rows = [float(t.get("y")) - 32 * 0.36 for t in group.iter("text") if t.get("font-size") == "32"]
    left = [min(v for c, v in ss.starts(page, y - 20).items() if c in (INK, HOT)) for y in rows]
    assert [round((x - left[1]) / key, 2) for x in left] == [-2, 0, 11, 5]


def test_realign_keeps_one_scale() -> None:
    items = [{"name": "拣货", "before": 12, "after": 1}, {"name": "复核", "before": 5, "after": 0}]
    texts = ["".join(t.itertext()) for t in _render(material="realign", object="parcel", unit="单", titles=["之前", "之后"], items=items).iter("text")]
    assert {"之前", "之后", "拣货 12 单", "拣货 1 单", "复核 0 单"} <= set(texts)
    flat = _render(material="realign", object="parcel", items=[{**i, "before": 0, "after": 0} for i in items])
    assert not any(p.get("fill") == HOT for p in flat.iter("path"))


@pytest.mark.parametrize("raw", [
    {"material": "offset", "items": []}, {"material": "offset", "items": LATE[:1]}, {"material": "offset", "items": LATE, "object": "蛋糕"},
    {"material": "offset", "items": [{"name": "甲"}, {"name": "乙", "value": 1}]}, {"material": "offset", "items": LATE, "box": [0, 0, 200, 90]},
    {"material": "realign", "items": [{"name": "甲", "before": 1, "after": -1}, {"name": "乙", "before": 1, "after": 1}]},
    {"material": "realign", "items": [{"name": "甲", "before": 1}, {"name": "乙", "before": 1, "after": 1}]},
    {"material": "realign", "titles": ["只有一个"], "items": [{"name": "甲", "before": 1, "after": 0}, {"name": "乙", "before": 1, "after": 1}]},
])
def test_impossible_slips_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError) as error:
        _render(**raw)
    assert re.search(r"[\u4e00-\u9fff]", str(error.value))


# ---------------------------------------------------------------- exemplars and the case


def test_exemplars_are_complete_flat_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    hot = {}
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = ET.fromstring((PAGES / f"{name}.svg").read_text("utf-8"))
        assert sum(e.tag.removeprefix(SVG) in {"path", "rect", "circle"} for e in root.iter()) <= 60
        assert not any(e.get("filter") or e.get("opacity") or e.get("stroke") for e in root.iter()), name
        hot[name] = any(e.get("fill") == HOT for e in root.iter())
        for text in root.iter(f"{SVG}text"):
            assert float(text.get("font-size")) >= 28 or text.get("font-size") == "22", name
    assert not hot["closing-cta"] and not hot["section-break"] and not hot["process-flow"] and sum(hot.values()) == 5


@pytest.mark.parametrize("folder, page, rows, pushed", [
    (PAGES, "data-spotlight", (150, 250, 350, 450, 530), [-64, 0, 96, 32, 256]),
    (PAGES, "process-flow", (100, 260, 420, 600), [-400, -280, -120, 0]),
    (CASE, "01_cover", (100, 260, 600), [0, 312, 0]), (CASE, "03_trouble", (300, 470, 620), [0, 210, 0]),
    (CASE, "09_close", (150, 300, 600), [0, 0, 70]),
])
def test_pages_are_pushed_as_far_as_they_say(folder: Path, page: str, rows: tuple, pushed: list) -> None:
    svg = (folder / f"{page}.svg").read_text("utf-8")
    if page == "data-spotlight":  # the line of the promised day runs down the page
        svg = re.sub(r'<rect x="230"[^>]*/>', "", svg)
    left = [min(v for c, v in ss.starts(svg, y).items() if c in (INK, HOT)) for y in rows]
    base = {"data-spotlight": 232, "process-flow": 486, "01_cover": 56, "03_trouble": 56, "09_close": 640}[page]
    assert [round(x - base, 1) for x in left] == pushed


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
    board = {"deck": "slip", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["慢一点的工具", "声屿 Aria", "急诊分诊", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help Early"])
def test_cover_titles_are_whole_and_clear_of_the_figure(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_slip_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()) != "副题")
    assert "".join(line.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", "")
    size = float(line.get("font-size"))
    assert all(56 + text_width(part, size, bold=True) < 700 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_everywhere() -> None:
    palette = STYLE["palette"]
    assert contrast(palette["text"], palette["accent"]) >= 4.5 and contrast(palette["accent_text"], palette["bg"]) >= 4.5
    for color in chart_kit.build_theme(STYLE).context_ramp:
        assert max(contrast(palette[k], color) for k in ("text", "bg")) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["交付延误复盘", "仓库错发率从百分之一降到千分之一", "提高准时率", "返工和质量问题"])
def test_recommended_for_what_does_not_line_up(topic: str) -> None:
    assert _rank(purpose="case-study", topic=topic)[0] == "slip"


def test_not_pushed_where_it_does_not_belong() -> None:
    for facts in ({"purpose": "training", "topic": "安装操作指南"}, {"purpose": "keynote", "topic": "非遗手艺"}, {"purpose": "product-launch", "topic": "新品发布"}):
        assert "slip" not in _rank(**facts)[:5]
    ranking = [s.preset for s in style_recommend.recommend_for_deck(ROOT / "evals/m14/stitch/meeting-notes")]
    assert ranking[0] == "swiss-data" and "slip" not in ranking[:3]
