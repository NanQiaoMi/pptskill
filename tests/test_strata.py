"""M19: the strata style: ground seen from the side, the depth is the value."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import chart_kit
import deck_lint
import layer_shapes as ls
import pytest
import style_recommend
import style_registry
import style_samples
import texture_kit
from chart_kit import contrast
from page_visuals import text_width
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/strata"
CASE = ROOT / "evals/m14/strata/essay/svg_output"
STYLE = style_registry.read_preset("strata")
TEAL = "#35D9C0"
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render({"box": [64, 150, 1152, 480], **raw}, STYLE))


def _valued(root: ET.Element) -> list[tuple[float, float]]:
    return [(float(e.get("data-value") or 0), ls.measured(e.get("d") or "")[0]) for e in root.iter() if e.get("data-value")]


# ---------------------------------------------------------------- shapes


def test_a_tilted_layer_is_equally_thick_everywhere() -> None:
    left, right = ls.measured(ls.path(ls.band(100, 84, 40, 900)))
    assert left == pytest.approx(84, abs=0.02) and right == pytest.approx(84, abs=0.02)
    assert ls.band(100, 84, 40, 900)[0] == (40, 101)


def test_layers_lie_on_each_other_and_stay_on_the_page() -> None:
    assert ls.stack([2, 6, 10], 14, 92) == [(92, 28), (120, 84), (204, 140)]
    for points in (ls.band(600, 400), ls.band(-80, 200), ls.band(700, 90)):
        assert points and all(0 <= x <= 1280 and -1e-6 <= y <= 720 + 1e-6 for x, y in points)
    assert ls.band(900, 50) == [] and ls.path([]) == ""


def test_a_ladder_has_one_rung_for_one_unit() -> None:
    drawn = ls.rungs(100, 50, 20, 7)
    assert drawn.count("M") == 2 + 7
    with pytest.raises(ls.LayerError):
        ls.rungs(100, 50, 5, 7)


@pytest.mark.parametrize("values", [[], [0], [-1, 2], [True], [float("nan")], ["3"]])
def test_impossible_layers_are_explained(values: list) -> None:
    with pytest.raises(ls.LayerError, match="数值"):
        ls.stack(values, 10)


def test_depth_finds_wrong_drawings_and_mixed_scales() -> None:
    page = lambda *shapes: f'<svg xmlns="http://www.w3.org/2000/svg">{"".join(shapes)}</svg>'  # noqa: E731
    shape = lambda deep, value, scale: f'<path d="{ls.path(ls.band(100, deep, 0, 200))}" data-value="{value}" data-scale="{scale}"/>'  # noqa: E731
    assert ls.depth(page(shape(60, 3, 20), shape(80, 4, 20))) == (2, "")
    assert "画出来" in ls.depth(page(shape(66, 3, 20)))[1]
    assert "比例" in ls.depth(page(shape(60, 3, 20), shape(80, 8, 10)))[1]


# ---------------------------------------------------------------- materials


@pytest.mark.parametrize("material, values", [("layers", [2, 6, 10, 22]), ("layers", [5, 5]), ("shaft", [2, 22]), ("shaft", [4, 9, 18])])
def test_the_depth_is_the_value(material: str, values: list[int]) -> None:
    group = _render(material=material, unit="小时", focus="第0项", items=[{"name": f"第{i}项", "value": v} for i, v in enumerate(values)])
    drawn = _valued(group)
    assert [v for v, _ in drawn] == values
    assert len({round(px / v, 1) for v, px in drawn}) == 1
    texts = " ".join("".join(t.itertext()) for t in group.iter("text"))
    assert all(f"{v} 小时" in texts for v in values)
    assert sum(e.get("fill") == TEAL for e in group.iter()) == 1


def test_a_well_has_as_many_rungs_as_its_value() -> None:
    group = _render(material="shaft", each=2, items=[{"name": "甲", "value": 8}, {"name": "乙", "value": 20}])
    ladders = [e.get("d", "").count("M") - 2 for e in group.iter("path") if e.get("fill") == STYLE["palette"]["surface"]]
    assert ladders == [4, 10]


@pytest.mark.parametrize("raw", [
    {"items": []}, {"items": [{"value": 1}] * 6}, {"items": [{"value": 0}]}, {"items": [{"value": "3"}]}, {"items": [{"value": 5}], "focus": "没有"},
    {"items": [{"value": 1}, {"value": 400}]}, {"items": [{"value": 5}], "scale": 900}, {"items": [{"name": "甲", "value": 1}, {"name": "乙", "value": 1}, {"name": "丙", "value": 40}], "size": 40},
    {"material": "shaft", "items": [{"value": 7}], "each": 2}, {"material": "shaft", "items": [{"value": 300}]}, {"material": "shaft", "items": [{"value": 1}, {"value": 90}], "each": 1},
    {"material": "shaft", "items": [{"name": "一个长得放不下的名字真的放不下", "value": 5}] * 4},
])
def test_impossible_drawings_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError) as error:
        _render(**{"material": "layers", **raw})
    assert re.search(r"[\u4e00-\u9fff]", str(error.value))


# ---------------------------------------------------------------- exemplars and the essay


def test_exemplars_are_complete_flat_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        svg = (PAGES / f"{name}.svg").read_text("utf-8")
        root = ET.fromstring(svg)
        shapes = [e for e in root.iter() if e.tag.removeprefix(SVG) in {"path", "rect", "circle"}]
        assert len(shapes) <= 60 and not any(e.get("filter") or e.get("opacity") or e.get("stroke") for e in root.iter()), name
        assert ls.depth(svg)[1] == "", name
        for text in root.iter(f"{SVG}text"):
            assert float(text.get("font-size")) >= 28 or text.get("font-size") == "22", name


def test_exemplars_draw_the_numbers_they_name() -> None:
    values = lambda name: [v for v, _ in _valued(ET.parse(PAGES / f"{name}.svg").getroot())]  # noqa: E731
    assert values("cover-hero") == [2, 3, 3] and values("two-column-compare") == [2, 22]
    assert values("data-spotlight") == [2, 2, 6, 6, 10, 10, 22, 22]  # both sides of the pit
    core = [e.get("d", "").count("M") for e in ET.parse(PAGES / "big-kpi.svg").getroot().iter(f"{SVG}path")]
    assert sum(core) == 47 and 3 in core


def _edge(name: str, row: int) -> list[tuple[int, int, int]]:
    with Image.open(PAGES / f"{name}.png") as image:
        return [image.convert("RGB").getpixel((x, row)) for x in range(8, 1272, 4)]


def test_the_pit_goes_on_below_the_page() -> None:
    above, below = _edge("data-spotlight", 719), _edge("statement", 0)
    far = [i for i, (a, b) in enumerate(zip(above, below)) if max(abs(p - q) for p, q in zip(a, b)) > 40]
    assert len(far) <= 6  # edges of the ladder may fall between two pixels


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
    board = {"deck": "strata", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []
    assert ls.main(["depth", str(tmp_path)]) == 0


def test_depth_says_when_there_is_nothing_to_measure(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert ls.main(["depth", str(tmp_path)]) == 2 and "没有页面" in capsys.readouterr().err


def test_the_essay_draws_what_it_says() -> None:
    pages = {p.stem: p.read_text("utf-8") for p in sorted(CASE.glob("*.svg"))}
    assert len(pages) == 8 and not any(ls.depth(svg)[1] for svg in pages.values())
    crowd = max((e.get("d") or "" for e in ET.fromstring(pages["06_people"]).iter(f"{SVG}path")), key=len)
    assert crowd.count("M") == 2 * 1200  # a head and a body each
    pipe = lambda name: [e.get("d") for e in ET.fromstring(pages[name]).iter(f"{SVG}path") if e.get("fill") == TEAL]  # noqa: E731
    assert pipe("01_cover") == pipe("08_measure") != []  # the last page comes back to the same pit


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["慢一点的工具", "声屿 Aria", "急诊分诊", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help Early"])
def test_cover_titles_are_whole_and_clear_of_the_well(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_strata_cover(STYLE, sample))
    lines = [t for t in root.iter(f"{SVG}text") if "".join(t.itertext()) not in ("副题", "")]
    assert "".join("".join(t.itertext()) for t in lines).replace(" ", "") == title.replace(" ", "")
    for line in lines:
        size = float(line.get("font-size"))
        rows = [part for part in (line.text, *(t.text for t in line)) if part and part.strip()]
        drops = sum(float(t.get("dy") or 0) for t in line)
        assert float(line.get("y")) + drops <= 690
        for words in rows:
            assert float(line.get("x")) + text_width(words, size, bold=True) < 940, words


def test_words_can_be_read_on_every_layer() -> None:
    palette, ramp = STYLE["palette"], chart_kit.build_theme(STYLE).context_ramp
    for soil in (palette["border"], ramp[0], ramp[2], palette["text"]):
        assert contrast(palette["surface"], soil) >= 4.5
    for soil in (palette["bg"], ramp[1], palette["accent"]):
        assert contrast(palette["text"], soil) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("facts", [
    {"purpose": "case-study", "topic": "一次事故复盘：根因在八年前"}, {"purpose": "tech-talk", "topic": "旧系统里的技术债"}, {"purpose": "keynote", "topic": "这个按钮的来历"}])
def test_recommended_for_things_with_a_past(facts: dict) -> None:
    assert "strata" in _rank(**facts)[:2]


def test_not_recommended_for_boards_or_launches() -> None:
    assert "strata" not in _rank(purpose="exec-report", topic="董事会季度复盘", data_density=80)[:5]
    assert "strata" not in _rank(purpose="exec-report", topic="合规审计报告")[:5]
    assert "strata" not in _rank(purpose="product-launch", topic="新品发布")[:5]


def test_the_future_still_belongs_to_long_shadows() -> None:
    assert _rank(purpose="keynote", topic="未来五年的长期投入")[0] == "longshadow"
    ranking = [s.preset for s in style_recommend.recommend_for_deck(ROOT / "evals/m14/stitch/meeting-notes")]
    assert ranking[0] == "swiss-data" and "strata" not in ranking[:3]
