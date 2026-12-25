"""M17: the ribbon style: one folded paper ribbon, as long as its values, that runs on from page to page."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import pytest
import ribbon_shapes as rs
import style_recommend
import style_registry
import style_samples
import texture_kit
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/ribbon"
STYLE = style_registry.read_preset("ribbon")
PINK, INK, FRONT, BACK, ORANGE = "#F8C6D2", "#062A1E", "#0B5A3E", "#083F2C", "#F2592C"
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"
DAY = [{"name": n, "value": v} for n, v in (("睡觉", 7), ("通勤", 1), ("上班", 9), ("路上", 1), ("看手机", 4), ("自己", 2))]


def _render(**raw) -> ET.Element:
    return ET.fromstring(texture_kit.render(raw, STYLE))


def _wide(text: str, size: float) -> float:
    return sum(size if ord(c) > 0x2E7F else size * 0.6 for c in text)



# ---------------------------------------------------------------- folding


def test_a_fold_keeps_the_centre_line_and_the_width() -> None:
    line = [(0, 0), (400, 0), (400, 200), (100, 200)]
    shapes = rs.fold(line, 80)
    # a stretch covers width × length: what one side of a fold gains, the other side loses
    for shape, a, b in zip(shapes, line, line[1:]):
        assert rs.area(shape) == pytest.approx(80 * math.dist(a, b))
    assert rs.length(line) == 900
    # both stretches meet on the same crease, along the sum of the two directions
    for one, two in zip(shapes, shapes[1:]):
        assert sorted((round(x, 6), round(y, 6)) for x, y in one[1:3]) == sorted((round(x, 6), round(y, 6)) for x, y in (two[0], two[3]))


@pytest.mark.parametrize("line", [[(0, 0)], [(0, 0), (0, 0)], [(0, 0), (300, 0), (600, 20)], [(0, 0), (300, 0), (300, 60), (0, 60)]])
def test_impossible_folds_are_explained(line: list) -> None:
    with pytest.raises(rs.RibbonError) as error:
        rs.fold(line, 80)
    assert re.search(r"[\u4e00-\u9fff]", str(error.value))


def test_clip_keeps_everything_on_the_page() -> None:
    shape = rs.clip(rs.fold([(-90, 100), (1400, 100)], 100)[0])
    assert {p[0] for p in shape} == {0.0, 1280.0} and rs.area(shape) == pytest.approx(128000)


# ---------------------------------------------------------------- measured stretches


@pytest.mark.parametrize(("values", "steps"), [
    ([7, 1, 9, 1, 4, 2], False), ([18, 8, 21], False), ([3], False), ([31, 58, 6, 44, 9], False), ([18, 8, 21], True), ([3, 2, 4, 2.5], True), ([5], True)])
def test_every_stretch_is_as_long_as_its_value(values: list[float], steps: bool) -> None:
    box = (40.0, 40.0, 1200.0, 640.0)
    unit, thick, laid = rs.lay(values, [f"{v}" for v in values], box, 24, _wide, steps=steps)
    assert [rs.length(s.points) / unit for s in laid] == pytest.approx(values)
    for one, two in zip(laid, laid[1:]):
        assert one.points[-1] == pytest.approx(two.points[0])  # one ribbon, never broken
    shapes = [p.shape for s in laid for p in s.shapes]
    assert all(box[0] - 0.1 <= x <= box[0] + box[2] + 0.1 and box[1] - 0.1 <= y <= box[1] + box[3] + 0.1 for s in shapes for x, y in s)
    assert all(rs._apart(shapes[i], shapes[j]) for i in range(len(shapes)) for j in range(i + 2, len(shapes)))
    for s in laid:  # words outside never lie on the ribbon
        if not s.label.inside:
            wide = _wide(s.label.text, 24)
            left = s.label.x - (wide if s.label.anchor == "end" else 0)
            rect = [(left, s.label.y - 20), (left + wide, s.label.y - 20), (left + wide, s.label.y + 4), (left, s.label.y + 4)]
            assert all(rs._apart(rect, shape) for shape in shapes)


def test_the_material_draws_what_was_measured() -> None:
    group = _render(material="ribbon_length", box=[40, 40, 1200, 560], unit="小时", focus="自己", items=DAY)
    assert [t.text for t in group.iter("text")] == [f"{i['name']} {i['value']} 小时" for i in DAY]
    fills = [p.get("fill") for p in group.iter("path")]
    assert fills.count(ORANGE) == 1 and set(fills) == {FRONT, BACK, ORANGE}
    area = {}
    for p in group.iter("path"):
        area[p.get("fill")] = area.get(p.get("fill"), 0) + rs.area([(float(a), float(b)) for a, b in re.findall(r"(-?[\d.]+) (-?[\d.]+)", p.get("d"))])
    assert area[ORANGE] / sum(area.values()) == pytest.approx(2 / 24, abs=0.002)


def test_two_ribbons_share_a_ruler_through_scale() -> None:
    def long(value: float) -> float:
        points = re.findall(r"(-?[\d.]+) (-?[\d.]+)", next(_render(material="ribbon_length", box=[40, 40, 1200, 200], scale=100, thick=100, items=[{"value": value}]).iter("path")).get("d"))
        return max(float(x) for x, _ in points) - min(float(x) for x, _ in points)

    assert long(9) == pytest.approx(900, abs=0.2) and long(4) == pytest.approx(400, abs=0.2)


@pytest.mark.parametrize("raw", [
    {"items": []}, {"items": [{"value": 1}] * 9}, {"items": [{"value": 0}]}, {"items": [{"value": True}]},
    {"items": DAY, "focus": "没有"}, {"items": DAY, "way": "spiral"}, {"items": [{"value": 1}, {"value": 90}, {"value": 1}]},
    {"items": DAY, "box": [0, 0, 400, 100]}, {"items": [{"name": "短", "value": 50}, {"value": 40}], "scale": 100},
    {"material": "ribbon_digits", "text": ""}, {"material": "ribbon_digits", "text": "12345"}, {"material": "ribbon_digits", "text": "5%"},
    {"material": "ribbon_digits", "text": "24", "focus": 3}, {"material": "ribbon_digits", "text": "24", "thick": 200},
])
def test_impossible_drawings_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError) as error:
        _render(**{"material": "ribbon_length", "box": [64, 100, 1152, 500], **raw})
    assert re.search(r"[\u4e00-\u9fff]", str(error.value))


# ---------------------------------------------------------------- digits


def _covered(char: str) -> list[str]:
    """The digit seen on a coarse grid of 5 × 9."""
    pieces = [p.shape for p in rs.digit(char, (0, 0, 250, 450), 50)]

    def on(x: float, y: float) -> bool:
        spot = [(x - 1, y - 1), (x + 1, y - 1), (x + 1, y + 1), (x - 1, y + 1)]
        return any(not rs._apart(spot, s) for s in pieces)

    return ["".join("#" if on(25 + 50 * c, 25 + 50 * r) else "." for c in range(5)) for r in range(9)]


def test_digits_have_the_right_strokes() -> None:
    top, middle, bottom = 0, 4, 8
    full = {"0": (1, 0, 1), "2": (1, 1, 1), "3": (1, 1, 1), "5": (1, 1, 1), "6": (1, 1, 1), "8": (1, 1, 1), "9": (1, 1, 1)}
    sides = {"0": "##", "2": ".#", "3": ".#", "5": "#.", "6": "#.", "8": "##", "9": "##"}
    lower = {"0": "##", "2": "#.", "3": ".#", "5": ".#", "6": "##", "8": "##", "9": ".#"}
    for char, bars in full.items():
        grid = _covered(char)
        assert tuple(int(grid[row][2] == "#") for row in (top, middle, bottom)) == bars, char
        assert grid[2][0] + grid[2][4] == sides[char], char
        assert grid[6][0] + grid[6][4] == lower[char], char
    assert len({tuple(_covered(str(i))) for i in range(10)}) == 10


@pytest.mark.parametrize("char", list("0123456789"))
def test_digits_stay_in_their_cell(char: str) -> None:
    points = [p for piece in rs.digit(char, (100, 50, 300, 500), 70) for p in piece.shape]
    assert min(x for x, _ in points) >= 99.9 and max(x for x, _ in points) <= 400.1
    assert min(y for _, y in points) == pytest.approx(50, abs=0.1) and max(y for _, y in points) == pytest.approx(550, abs=0.1)


# ---------------------------------------------------------------- from one page to the next


def _strip(*points: tuple[float, float], width: float = 100, color: str = FRONT) -> str:
    return "".join(f'<path d="{texture_kit.polygon(rs.clip(s))}" fill="{color}"/>' for s in rs.fold(points, width))


def _svg(body: str) -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg">{body}</svg>'


def test_seams_join_only_in_the_same_colour_and_place() -> None:
    out = _svg(_strip((200, 300), (1400, 300)))
    assert rs.seam(out, _svg(_strip((-90, 300), (600, 300)))) == "joined"
    assert rs.seam(_svg(_strip((200, 300), (900, 300))), _svg(_strip((300, 500), (900, 500)))) == "cut"
    for wrong in (_strip((-90, 304), (600, 304)), _strip((-90, 300), (600, 300), width=120), _strip((-90, 300), (600, 300), color=BACK), ""):
        assert "页边" in rs.seam(out, _svg(wrong))
    assert "页边" in rs.seam(_svg(""), _svg(_strip((-90, 300), (600, 300))))
    assert rs.seam(_svg(_strip((400, 100), (400, 900))), _svg(_strip((400, -90), (400, 300)))) == "joined"


def test_exemplars_join_up_and_the_command_says_so(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    pages = [(PAGES / f"{name}.svg").read_text("utf-8") for name in ORDER]
    assert [rs.seam(a, b) for a, b in zip(pages, pages[1:])] == ["joined", "cut", "cut", "joined", "cut", "cut", "joined"]
    (tmp_path / "svg_output").mkdir()
    for i, page in enumerate(pages[:2], 1):
        (tmp_path / f"svg_output/{i:02d}.svg").write_text(page, "utf-8")
    assert rs.main(["seams", str(tmp_path)]) == 0 and "接上" in capsys.readouterr().out
    (tmp_path / "svg_output/02.svg").write_text(pages[2], "utf-8")
    assert rs.main(["seams", str(tmp_path)]) == 1


# ---------------------------------------------------------------- exemplars


def test_exemplars_are_complete_flat_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = ET.parse(PAGES / f"{name}.svg").getroot()
        marks = [e for e in root.iter() if e.tag.removeprefix(SVG) in {"path", "rect"}]
        assert len(marks) <= 60 and not any(e.get("filter") or e.get("opacity") or e.get("stroke") for e in root.iter()), name
        assert {t.get("fill") for t in root.iter(f"{SVG}text")} <= {INK, "#FFFFFF"}, name
        assert len({m.get("fill") for m in marks} - {PINK}) <= 3, name


def test_the_comparison_folds_the_same_length() -> None:
    root = ET.parse(PAGES / "two-column-compare.svg").getroot()
    area = {}
    for name in ("before-diagram", "after-diagram"):
        group = next(g for g in root.iter(f"{SVG}g") if g.get("id") == name)
        area[name] = [rs.area([(float(a), float(b)) for a, b in re.findall(r"(-?[\d.]+) (-?[\d.]+)", p.get("d"))]) for p in group.iter(f"{SVG}path")]
    assert sum(area["after-diagram"]) == pytest.approx(sum(area["before-diagram"]), rel=0.001)
    assert area["after-diagram"][1] / sum(area["after-diagram"]) == pytest.approx(0.25, abs=0.001)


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
    board = {"deck": "ribbon", "canvas": "ppt169", "language": "zh-CN", "motion_language": "material", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["把一天折开", "声屿 Aria", "怎样在不加班的前提下每天为自己多省出一个小时", "How a Small Team Folded Its Week and Won Back a Day"])
def test_cover_titles_are_whole_and_clear_of_the_ribbon(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_ribbon_cover(STYLE, sample))
    lines = list(next(g for g in root.iter(f"{SVG}g") if g.get("id") == "headline").iter(f"{SVG}text"))
    assert 1 <= len(lines) <= 5
    assert "".join("".join(t.itertext()) for t in lines).replace(" ", "") == title.replace(" ", "")
    assert max(float(t.get("y")) for t in lines) < 500  # the band with the subtitle starts at 515


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("facts", [
    {"purpose": "keynote", "topic": "一天的时间分配与作息"}, {"purpose": "case-study", "topic": "官网改版前后对比"}, {"purpose": "exec-report", "topic": "系统分阶段迁移计划"}])
def test_recommended_for_changes_and_where_time_goes(facts: dict) -> None:
    assert "ribbon" in _rank(**facts)[:2]


def test_not_recommended_for_boards_or_lyrical_topics() -> None:
    assert "ribbon" not in _rank(purpose="exec-report", topic="董事会季度复盘", data_density=80)[:5]
    assert "ribbon" not in _rank(purpose="exec-report", topic="合规审计报告")[:5]
    assert "ribbon" not in _rank(purpose="keynote", topic="诗歌与古镇文化", tone_text="克制 留白")[:5]


def test_neighbours_keep_their_topics() -> None:
    assert _rank(purpose="case-study", topic="跨部门审批流程优化")[0] == "metro"
    assert _rank(purpose="training", topic="设备安装操作指南", tone_text="步骤清楚")[0] == "clear-manual"
    assert _rank(purpose="case-study", topic="顾客体验与排队等候时间")[0] == "comic"


# ---------------------------------------------------------------- the training deck


def test_the_training_deck_joins_up_and_keeps_its_scale() -> None:
    pages = [p.read_text("utf-8") for p in sorted((ROOT / "evals/m14/ribbon/training/svg_output").glob("*.svg"))]
    seams = [rs.seam(a, b) for a, b in zip(pages, pages[1:])]
    assert len(pages) == 10 and set(seams) == {"joined", "cut"} and seams.count("joined") == 5
    area = {}
    for d, fill in re.findall(r'<path d="([^"]+)" fill="([^"]+)"', pages[1]):
        area[fill] = area.get(fill, 0) + rs.area([(float(a), float(b)) for a, b in re.findall(r"(-?[\d.]+) (-?[\d.]+)", d)])
    assert area[ORANGE] / sum(area.values()) == pytest.approx(21 / 47, abs=0.002)  # 47 incidents, 21 skipped the process
