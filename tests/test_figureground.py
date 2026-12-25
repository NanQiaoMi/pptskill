"""M18: the figureground style: one line, two pictures; the dark area is the number."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import chart_kit
import deck_lint
import figure_shapes as shapes
import pytest
import style_recommend
import style_registry
import style_samples
import texture_kit
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/figureground"
CASE = ROOT / "evals/m14/figureground/case-study/svg_output"
STYLE = style_registry.read_preset("figureground")
MINT, INK, RED, DEEP, PALE = "#9FE0C5", "#0C2A24", "#FF5636", "#A3200C", "#D3F3E5"
SVG = "{http://www.w3.org/2000/svg}"
PAGE = 1280 * 720
ORDER = {
    "cover-hero": "cover", "section-break": "section", "big-kpi": "content", "data-spotlight": "content",
    "statement": "content", "two-column-compare": "content", "process-flow": "content", "closing-cta": "ending",
}


def _points(d: str) -> shapes.Shape:
    """The corners of a path; a curve is followed closely enough to measure its area."""
    out: shapes.Shape = []
    for command, raw in re.findall(r"([MLHVCQZ])([^MLHVCQZ]*)", d):
        v = [float(n) for n in re.findall(r"-?\d*\.?\d+", raw)]
        if command in "ML":
            out += zip(v[::2], v[1::2])
        elif command == "H":
            out += [(x, out[-1][1]) for x in v]
        elif command == "V":
            out += [(out[-1][0], y) for y in v]
        elif command == "C":
            for i in range(0, len(v), 6):
                out += shapes.curve(out[-1], (v[i], v[i + 1]), (v[i + 2], v[i + 3]), (v[i + 4], v[i + 5]))
        elif command == "Q":
            for i in range(0, len(v), 4):
                (ax, ay), (bx, by, cx, cy) = out[-1], v[i : i + 4]
                out += shapes.curve((ax, ay), (ax + (bx - ax) * 2 / 3, ay + (by - ay) * 2 / 3), (cx + (bx - cx) * 2 / 3, cy + (by - cy) * 2 / 3), (cx, cy))
    return out


def _outlines(root: ET.Element) -> list[tuple[str, shapes.Shape]]:
    out = []
    for e in root.iter():
        kind = e.tag.removeprefix(SVG)
        if kind == "path":
            out += [(e.get("fill"), _points("M" + run)) for run in e.get("d").split("M")[1:]]
        elif kind == "rect":
            x, y, w, h = (float(e.get(k)) for k in ("x", "y", "width", "height"))
            out.append((e.get("fill"), [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]))
    return out


def _areas(root: ET.Element, color: str) -> list[float]:
    return [shapes.extent(shape) for fill, shape in _outlines(root) if fill == color]


def _read(folder: Path, name: str) -> ET.Element:
    return ET.parse(folder / f"{name}.svg").getroot()


# ---------------------------------------------------------------- exemplars


def test_exemplars_are_complete_flat_and_reach_the_edge() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    reaching = 0
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = _read(PAGES, name)
        assert len([e for e in root.iter() if e.tag.removeprefix(SVG) in {"path", "rect", "circle"}]) <= 60, name
        assert not any(e.get(k) for e in root.iter() for k in ("filter", "opacity", "stroke")), name
        assert {e.get("fill") for e in root.iter()} - {None} <= {MINT, INK, RED}, name
        spots = [p for g in root.iter(f"{SVG}g") for _, shape in _outlines(g) for p in shape]
        assert all(-0.1 <= x <= 1280.1 and -0.1 <= y <= 720.1 for x, y in spots), name
        reaching += any(x < 0.1 or x > 1279.9 or y < 0.1 or y > 719.9 for x, y in spots)
    assert reaching == 8


def test_exemplar_areas_are_their_numbers() -> None:
    whole, *light = _areas(_read(PAGES, "data-spotlight"), INK) + _areas(next(g for g in _read(PAGES, "data-spotlight") if g.get("id") == "back-picture"), MINT)
    assert whole == pytest.approx(PAGE) and sum(light) / PAGE == pytest.approx(0.38, abs=0.001)
    assert sum(_areas(_read(PAGES, "two-column-compare"), INK)) / PAGE == pytest.approx(6 / 14, abs=0.001)
    [stairs] = [shape for fill, shape in _outlines(_read(PAGES, "process-flow")) if fill == INK]
    levels = sorted({720 - y for _, y in stairs} - {0})
    assert [v / levels[0] for v in levels] == pytest.approx([1, 2, 3])  # 2, 4 and 6 hours


def test_exemplar_deck_has_no_findings(tmp_path: Path) -> None:
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "style.json").write_text(json.dumps(STYLE, ensure_ascii=False), "utf-8")
    slides = []
    for number, (name, role) in enumerate(ORDER.items(), 1):
        slide = f"{number:02d}_{name}"
        shutil.copy(PAGES / f"{name}.svg", tmp_path / "svg_output" / f"{slide}.svg")
        ids = [g.get("id") for g in _read(PAGES, name).findall(f"{SVG}g") if g.get("data-pptx-role") is None]
        slides.append({
            "id": slide, "role": role, "archetype": name, "message": name, "content": {}, "hierarchy": ids, "images": [],
            "density": "anchor" if role != "content" else "breathing",
            "motion": {"units": [{"id": i, "role": "hero" if not n else "secondary"} for n, i in enumerate(ids)], "transition": "default"},
        })
    board = {"deck": "figureground", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


def test_text_colors_are_readable_where_the_guide_puts_them() -> None:
    theme = chart_kit.build_theme(STYLE)
    assert (theme.accent, theme.bg) == (RED, MINT)
    for ink, ground in ((INK, MINT), (MINT, INK), (DEEP, MINT), (RED, INK), ("#1F5A4B", MINT), (INK, PALE)):
        assert chart_kit.contrast(ink, ground) >= 4.5, (ink, ground)


# ---------------------------------------------------------------- shapes


def test_the_two_hands_are_one_hand_turned_round() -> None:
    dark = shapes.hands()
    assert shapes.extent(dark) / PAGE == pytest.approx(0.5, abs=1e-6)
    line = [p for p in dark if 1 < p[0] < 1279]
    assert all(min(abs(x - a) + abs(y - b) for a, b in line) < 0.01 for x, y in shapes.turned(line))
    assert len(shapes.nails()) == len(shapes.nails(side="light")) == 5
    assert all(0 <= x <= 1280 and 0 <= y <= 720 for x, y in shapes.hands(270))
    for shift in (-1, 321):
        with pytest.raises(shapes.FigureError, match="[一-鿿]"):
            shapes.hands(shift)


@pytest.mark.parametrize("edge", shapes.EDGES)
@pytest.mark.parametrize("box", [(0, 0, 1280, 720), (64, 150, 1152, 490)])
def test_the_dark_side_takes_exactly_its_share(edge: str, box: tuple[int, int, int, int]) -> None:
    for share in (0.5, 0.62, 0.7):
        root = ET.fromstring(texture_kit.render({"material": "split", "edge": edge, "share": share, "box": list(box)}, STYLE))
        light = MINT if box[0] == 0 else PALE
        whole, *cut = _areas(root, light)
        assert whole == pytest.approx(box[2] * box[3])
        assert (sum(_areas(root, INK)) - sum(cut)) / whole == pytest.approx(share, abs=0.002)


@pytest.mark.parametrize("values", [[20, 55, 90], [30, 31], [12, 40, 41, 60, 80, 99]])
def test_each_period_covers_its_value(values: list[float]) -> None:
    raw = {"material": "tide", "box": [0, 60, 1280, 600], "size": 36, "items": [{"name": "期", "value": v} for v in values]}
    rows = _areas(ET.fromstring(texture_kit.render(raw, STYLE)), INK)
    assert [a / (1280 * 600 / len(values)) for a in rows] == pytest.approx([v / 100 for v in values], abs=0.002)


@pytest.mark.parametrize("raw", [
    {"material": "split", "edge": "vase"}, {"material": "split", "edge": "cup", "share": 0.3}, {"material": "split", "edge": "sun", "share": 0.9},
    {"material": "split", "share": 1.4}, {"material": "split", "dark": "62%"}, {"material": "split", "box": [0, 0, 200, 100]},
    {"material": "split", "edge": "fingers", "share": 0.3, "dark": {"label": "很长很长很长的一句话"}},
    {"material": "tide", "items": [{"value": 1}]}, {"material": "tide", "items": [{"value": 0}, {"value": 10}]}, {"material": "tide", "items": [{"value": True}, {"value": 10}]},
    {"material": "tide", "items": [{"value": 120}, {"value": 10}]}, {"material": "tide", "items": [{"value": 1}, {"value": 90}]},
    {"material": "tide", "items": [{"name": "一段长得怎么也放不下而且还在继续往下写的名字真的放不下", "value": 50}] * 2, "size": 90}])
def test_impossible_drawings_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError, match="[一-鿿]"):
        texture_kit.render({"box": [60, 60, 1160, 600], **raw}, STYLE)


# ---------------------------------------------------------------- the case study


def test_the_tick_is_a_twelfth_of_the_cross_and_the_band_is_the_cost() -> None:
    cross = [shape for fill, shape in _outlines(_read(CASE, "02_problem")) if fill == INK]
    assert len(cross) == 2
    # the two tapes overlap in a rhombus: width² / sin(angle between them)
    slope = 0.5625
    sine = 2 * slope / (1 + slope**2)
    area = sum(map(shapes.extent, cross)) - 104**2 / sine
    result = _outlines(_read(CASE, "06_result"))
    [tick] = [s for fill, s in result if fill == INK and len(s) > 4]
    [band] = [s for fill, s in result if fill == INK and len(s) == 4]
    assert shapes.extent(tick) / area == pytest.approx(0.1 / 1.2, abs=0.0005)
    assert shapes.extent(band) / PAGE == pytest.approx(46 / 340, abs=0.0005)


def test_the_roofs_are_as_wide_as_the_weeks() -> None:
    roofs = next(g for g in _read(CASE, "05_rollout") if g.get("id") == "chart-roofs")
    widths = [max(x for x, _ in s) - min(x for x, _ in s) for _, s in _outlines(roofs)]
    assert len(widths) == 6
    assert sum(widths[:2]) / sum(widths) == pytest.approx(6 / 16)


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一间店，两个人", "自建还是外包", "声屿 Aria", "河道治理五年回顾", "客户为什么愿意再来第二次：一家社区门店十二年的会员经营和三次取舍", "One Shop, Two Owners and Twelve Honest Years"])
def test_cover_titles_are_whole_and_stay_on_the_page(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_figureground_cover(STYLE, sample))
    heads = [g for g in root.iter(f"{SVG}g") if (g.get("id") or "").startswith("headline")]
    lines = ["".join(t.itertext()) for g in heads for t in g.iter(f"{SVG}text")]
    plain = lambda s: re.sub(r"[\s，]", "", s)  # noqa: E731 - the comma goes when each half gets its own palm
    assert plain("".join(lines)) == plain(title)
    assert max(float(t.get("y")) for g in heads for t in g.iter(f"{SVG}text")) < 640


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("facts", [
    {"purpose": "keynote", "topic": "两难：自建还是外包"}, {"purpose": "pitch", "topic": "战略合作：两家公司的双赢"},
    {"purpose": "case-study", "topic": "一次取舍的前后对比"}])
def test_recommended_for_two_sides(facts: dict) -> None:
    assert "figureground" in _rank(**facts)[:2]


@pytest.mark.parametrize("facts", [
    {"purpose": "exec-report", "topic": "董事会季度复盘", "data_density": 80}, {"purpose": "exec-report", "topic": "董事会：投资方案的取舍", "data_density": 80},
    {"purpose": "training", "topic": "合规培训"}, {"purpose": "exec-report", "topic": "财务审计"}])
def test_not_recommended_for_boards_finance_or_compliance(facts: dict) -> None:
    assert "figureground" not in _rank(**facts)[:5]
