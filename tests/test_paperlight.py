"""M20: the paperlight style: sheets of paper with openings, light in the deepest one, areas are the numbers."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import paper_shapes as ps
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
PAGES = REFERENCES / "exemplars/paperlight"
CASE = ROOT / "evals/m14/paperlight/launch/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/paperlight.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"
COUNTS = [{"name": "路过", "value": 240}, {"name": "进来", "value": 150}, {"name": "坐下", "value": 96}, {"name": "留下", "value": 42}]


# ---------------------------------------------------------------- shapes


def test_door_areas_are_the_values() -> None:
    values = [240, 150, 96, 42]
    found = [ps.area(ps._flat(ps.arch(*d))[0]) for d in ps.nested(values, (560, 64, 640, 600))]
    for value, size in zip(values, found):
        assert size / found[0] == pytest.approx(value / 240, abs=0.002)


@pytest.mark.parametrize("values", [[5], [3, 3], [2, 5], [6, 5, 4, 3, 2, 1], [4, 0], [4, "2"]])
def test_impossible_doors_are_explained(values: list) -> None:
    with pytest.raises(ps.PaperError, match=r"[\u4e00-\u9fff]"):
        ps.nested(values, (0, 0, 600, 600))


def test_windows_are_counted_and_inside() -> None:
    panes = ps.windows(52, 13, (100, 100, 520, 320))
    assert len(panes) == 52 and len({(round(a), round(b)) for a, b, _, _ in panes}) == 52
    assert all(100 <= a and a + c <= 620 and 100 <= b and b + d <= 420 for a, b, c, d in panes)
    for bad in ((1, 1, (0, 0, 500, 500)), (121, 20, (0, 0, 900, 600)), (100, 50, (0, 0, 300, 300))):
        with pytest.raises(ps.PaperError):
            ps.windows(*bad)


def test_slopes_are_straight_steps_and_caverns_never_repeat() -> None:
    assert not re.search("[CA]", ps.slope([(0, 500), (600, 400), (1280, 450)]))
    with pytest.raises(ps.PaperError):
        ps.slope([(0, 500), (0, 400)])
    holes = ps.cavern(900, 360, 400, 300, 6)
    sizes = [ps.area(h) for h in holes]
    assert sizes == sorted(sizes, reverse=True) and holes == ps.cavern(900, 360, 400, 300, 6)


def test_areas_from_the_command_line(capsys: pytest.CaptureFixture[str]) -> None:
    assert ps.main(["areas", str(PAGES / "data-spotlight.svg")]) == 0
    assert [float(q) for q in re.findall(r"([\d.]+)%", capsys.readouterr().out)] == [100, 62.5, 40, 17.5]
    assert ps.main([]) == 2


# ---------------------------------------------------------------- materials


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render({"id": "texture-diagram", "box": [320, 90, 640, 600], **raw}, STYLE))


def test_doors_say_every_number_and_light_the_last() -> None:
    group = _render(material="doors", unit="人", items=COUNTS)
    texts = ["".join(t.itertext()) for t in group.iter("text")]
    assert {"路过 240 人", "进来 150 人", "坐下 96 人", "42", "留下"} <= set(texts)
    assert sum(p.get("fill") == ps.LIGHT for p in group.iter("path")) == 1
    assert not any(p.get("filter") for p in group.iter())
    assert sum(p.get("filter") == "url(#paper)" for p in _render(material="doors", items=COUNTS, shadow="paper").iter("path")) == 3


@pytest.mark.parametrize("dark, which", [(3, [1, 8, 30]), (0, None), (30, None), (7, None)])
def test_every_window_is_lit_or_shut(dark: int, which: list | None) -> None:
    raw = {"material": "litwindows", "count": 30, "dark": dark, "columns": 10, **({"which": which} if which else {})}
    paths = [p for p in _render(**raw).iter("path")]
    lit = sum(p.get("d").count("M") for p in paths if p.get("fill") == ps.LIGHT)
    wall = next(p for p in paths if p.get("fill-rule") == "evenodd")
    assert lit == 30 - dark and wall.get("d").count("M") == 31


@pytest.mark.parametrize("raw", [
    {"material": "doors"}, {"material": "doors", "items": COUNTS[:1]}, {"material": "doors", "items": COUNTS[::-1]},
    {"material": "doors", "items": [{"name": "甲", "value": 100}, {"name": "乙", "value": 98}]},
    {"material": "doors", "items": COUNTS, "box": [0, 0, 120, 120]}, {"material": "doors", "items": COUNTS, "shadow": "a) b"},
    {"material": "doors", "items": [{"name": "甲", "value": 1000}, {"name": "乙", "value": 2}]},
    {"material": "litwindows"}, {"material": "litwindows", "count": 10, "dark": 11}, {"material": "litwindows", "count": 10, "dark": 2, "which": [1]},
    {"material": "litwindows", "count": 10, "dark": 1, "which": [11]}, {"material": "litwindows", "count": 500},
])
def test_impossible_paper_is_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match=r"[\u4e00-\u9fff]"):
        _render(**raw)


# ---------------------------------------------------------------- exemplars and the case


def test_exemplars_are_complete_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = ET.fromstring((PAGES / f"{name}.svg").read_text("utf-8"))
        assert sum(e.tag.removeprefix(SVG) in {"path", "rect", "circle"} for e in root.iter()) <= 60, name
        assert all(float(t.get("font-size")) >= 22 for t in root.iter(f"{SVG}text")), name


@pytest.mark.parametrize("page", [*PAGES.glob("*.svg"), *CASE.glob("*.svg")], ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_one_light_falls_on_every_sheet(page: Path) -> None:
    """Shadows come from the two of the style, sit on shapes only, and there are not too many for PowerPoint."""
    root = ET.fromstring(page.read_text("utf-8"))
    made = {f.get("id"): f[0].attrib for f in root.iter(f"{SVG}filter")}
    assert set(made) == {"paper", "paper-small"} and all(float(a["dx"]) > 0 and float(a["dy"]) > 0 for a in made.values())
    used = [e for e in root.iter() if e.get("filter")]
    assert 0 < len(used) <= 30
    assert {e.tag.removeprefix(SVG) for e in used} <= {"path", "rect", "circle"}
    assert {e.get("filter") for e in used} <= {"url(#paper)", "url(#paper-small)"}


def _holes(svg: str, group: str) -> list[ET.Element]:
    node = next(g for g in ET.fromstring(svg).iter(f"{SVG}g") if g.get("id") == group)
    return [p for p in node.iter(f"{SVG}path") if p.get("fill-rule") == "evenodd"]


def test_counted_pages_hold_as_many_windows_as_they_say() -> None:
    wall = _holes((PAGES / "big-kpi.svg").read_text("utf-8"), "windows-diagram")[0]
    assert wall.get("d").count("M") - 1 == 52
    blocks = _holes((CASE / "03_volume.svg").read_text("utf-8"), "windows-diagram")
    assert [p.get("d").count("M") - 1 for p in blocks] == [40, 36, 24]
    lit = [p for p in ET.fromstring((CASE / "03_volume.svg").read_text("utf-8")).iter(f"{SVG}path") if p.get("fill") == ps.LIGHT]
    assert sum(p.get("d").count("M") for p in lit) == 58
    ring = _holes((CASE / "07_result.svg").read_text("utf-8"), "doors-diagram")[0]
    outer, inner = (ps.area(r) for r in ps._flat(ring.get("d")))
    assert inner / outer == pytest.approx(0.77, abs=0.002)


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
    board = {"deck": "paperlight", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["慢一点的工具", "声屿 Aria", "急诊分诊", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help Early"])
def test_cover_titles_are_whole_and_clear_of_the_paper(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_paperlight_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()) != "副题")
    assert "".join(line.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", "")
    size = float(line.get("font-size"))
    assert all(60 + text_width(part, size, bold=True) < 640 for part in (line.text, *(t.text for t in line)) if part and part.strip())


def test_words_can_be_read_on_the_sheets_that_carry_them() -> None:
    ink, cream = STYLE["palette"]["text"], "#FFF3DC"
    assert all(contrast(ink, c) >= 4.5 for c in ps.LAYERS[:4]) and all(contrast(cream, c) >= 4.5 for c in ps.LAYERS[5:])


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["山村图书馆的一年", "绘本馆开业", "民宿品牌故事", "社区书店的夜读计划"])
def test_recommended_for_what_glows_inside(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic, tone_text="温暖")[0] == "paperlight"


def test_not_pushed_where_it_does_not_belong() -> None:
    assert style_registry.flagships()[30] == "paperlight"
    for facts in ({"purpose": "exec-report", "topic": "董事会经营复盘", "data_density": 70}, {"purpose": "training", "topic": "安装操作指南"}, {"purpose": "tech-talk", "topic": "数据库架构"}):
        assert "paperlight" not in _rank(**facts)[:5]
