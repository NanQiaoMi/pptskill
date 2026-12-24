"""M14 PR N7: the art-deco style: strict symmetry, flat gold, and shapes whose number is the number."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import chart_kit
import deck_lint
import pytest
import style_recommend
import style_registry
import style_samples
import texture_kit
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/art-deco"
STYLE = style_registry.read_preset("art-deco")
INKS = {"#0F3B34", "#082621", "#17503F", "#DDB25A", "#F6EAD0", "#8C2232", "#6A1626", "#558C7B"}
ORDER = {
    "cover-hero": "cover", "section-break": "section", "statement": "content", "big-kpi": "content",
    "data-spotlight": "content", "two-column-compare": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _cells(style: dict = STYLE, **raw) -> dict[str, list[list[tuple[float, float]]]]:
    group = ET.fromstring(texture_kit.render({"box": [128, 152, 1024, 490], "material": "seats", **raw}, style))
    return {p.get("fill"): _rings(p.get("d")) for p in group.iter("path")}


def _rings(d: str) -> list[list[tuple[float, float]]]:
    return [[(float(a), float(b)) for a, b in re.findall(r"(-?[\d.]+) (-?[\d.]+)", part)] for part in d.split("M")[1:]]


# ---------------------------------------------------------------- exemplars


def test_exemplars_are_complete_and_light() -> None:
    assert {p.stem for p in PAGES.glob("*.svg")} == set(ORDER)
    for name in ORDER:
        with Image.open(PAGES / f"{name}.png") as image:
            assert image.size == (1280, 720)
        assert "不要照抄" in (PAGES / f"{name}.md").read_text("utf-8")
        root = ET.parse(PAGES / f"{name}.svg").getroot()
        shapes = [e for e in root.iter() if e.tag.removeprefix(SVG) in {"path", "rect", "circle", "line", "polygon"}]
        assert len(shapes) <= 60, name


def test_flat_colours_only_and_wine_never_writes() -> None:
    for page in PAGES.glob("*.svg"):
        root = ET.parse(page).getroot()
        assert {e.get("fill") for e in root.iter() if e.get("fill")} <= INKS, page.stem
        assert not any(e.get("stroke") or e.get("filter") or e.get("opacity") for e in root.iter()), page.stem
        assert "Gradient" not in page.read_text("utf-8")
        assert not {t.get("fill") for t in root.iter(f"{SVG}text")} & {"#8C2232", "#6A1626", "#558C7B"}, page.stem


def test_the_numbers_on_the_pages_are_the_numbers_drawn() -> None:
    seats = {p.get("fill"): len(_rings(p.get("d"))) for p in ET.parse(PAGES / "data-spotlight.svg").getroot().iter(f"{SVG}path")}
    assert seats["#DDB25A"] == 1032 and seats["#558C7B"] == 168
    assert "余票 168 张" in (PAGES / "closing-cta.svg").read_text("utf-8")
    ring = {p.get("fill"): len(_rings(p.get("d"))) for p in ET.parse(PAGES / "big-kpi.svg").getroot().iter(f"{SVG}path")}
    assert ring["#DDB25A"] == 42 and ring["#558C7B"] == 18
    page = ET.parse(PAGES / "two-column-compare.svg").getroot()
    height = {}
    for g in page.findall(f"{SVG}g"):
        if g.get("id") in {"above-diagram", "below-diagram"}:
            ys = [y for ring in _rings(g.find(f"{SVG}path").get("d")) for _, y in ring]
            height[g.get("id")] = max(ys) - min(ys)
    assert height["below-diagram"] / height["above-diagram"] == pytest.approx(3100 / 1900, rel=0.01)


def test_exemplar_deck_has_no_findings(tmp_path: Path) -> None:
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "style.json").write_text(json.dumps(STYLE, ensure_ascii=False), "utf-8")
    slides = []
    for number, (name, role) in enumerate(ORDER.items(), 1):
        slide = f"{number:02d}_{name}"
        shutil.copy(PAGES / f"{name}.svg", tmp_path / "svg_output" / f"{slide}.svg")
        root = ET.parse(PAGES / f"{name}.svg").getroot()
        ids = [g.get("id") for g in root.findall(f"{SVG}g") if g.get("data-pptx-role") is None]
        slides.append({
            "id": slide, "role": role, "archetype": name, "message": name, "content": {}, "hierarchy": ids, "images": [],
            "density": "anchor" if role != "content" else "breathing",
            "motion": {"units": [{"id": i, "role": "hero" if not n else "secondary"} for n, i in enumerate(ids)], "transition": "default"},
        })
    board = {"deck": "art-deco", "canvas": "ppt169", "language": "zh-CN", "motion_language": "apple", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- seats and rays


@pytest.mark.parametrize(("count", "lit"), [(1200, 1032), (101, 50), (777, 0), (777, 777), (40, 3), (2000, 1999)])
def test_one_cell_for_one(count: int, lit: int) -> None:
    cells = _cells(count=count, lit=lit)
    assert len(cells.get("#DDB25A", [])) == lit
    assert len(cells.get("#558C7B", [])) == count - lit
    points = [p for rings in cells.values() for ring in rings for p in ring]
    assert all(127 <= x <= 1153 and 151 <= y <= 643 for x, y in points)


@pytest.mark.parametrize("preset", style_registry.flagships())
def test_every_style_can_seat_people(preset: str) -> None:
    assert sum(map(len, _cells(style_registry.read_preset(preset), count=300, lit=120).values())) == 300


def test_empty_seats_are_balanced_at_the_back() -> None:
    dark = [(sum(x for x, _ in r) / 4, sum(y for _, y in r) / 4) for r in _cells(count=1200, lit=1032)["#558C7B"]]
    left = sum(x < 640 for x, _ in dark)
    assert abs(left - (len(dark) - left)) <= 3
    lit = [r for r in _cells(count=1200, lit=1032)["#DDB25A"]]
    reach = lambda x, y: math.hypot(x - 640, y - 652)  # noqa: E731
    assert min(reach(*p) for p in dark) > min(reach(*p) for r in lit for p in r) + 100


@pytest.mark.parametrize("raw", [{"count": 39}, {"count": 2001}, {"count": 100, "lit": 101}, {"count": True}, {"count": 2000, "box": [100, 100, 200, 90]}])
def test_impossible_fans_are_explained(raw: dict) -> None:
    with pytest.raises(texture_kit.TextureError):
        _cells(**raw)


def test_a_full_ring_fills_clockwise_from_twelve() -> None:
    raw = {"material": "rays", "box": [400, 150, 480, 480], "count": 60, "lit": 15, "full": True}
    group = ET.fromstring(texture_kit.render(raw, STYLE))
    cells = {p.get("fill"): _rings(p.get("d")) for p in group.iter("path")}
    assert len(cells["#DDB25A"]) == 15 and len(cells["#558C7B"]) == 45
    assert all(x > 640 and y < 390 for ring in cells["#DDB25A"] for x, y in ring)  # the first quarter, top right


def test_flutes_stay_inside_the_bar() -> None:
    assert chart_kit.build_theme(STYLE).texture == "flute"
    for box in ((100, 100, 400, 40), (100, 100, 40, 400), (100, 100, 14, 14)):
        for ring in _rings(texture_kit.bar_texture("flute", box, "a")):
            assert all(box[0] < x < box[0] + box[2] and box[1] < y < box[1] + box[3] for x, y in ring)


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["声屿 Aria", "二〇二六年度颁奖晚会：把掌声留给台下的每一个人", "An Evening for the People Behind the Curtain"])
def test_sample_title_stays_on_the_sign(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN" if title[0] > "z" else "en-US", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_deco_cover(STYLE, sample))
    head = next(g for g in root.iter(f"{SVG}g") if g.get("id") == "headline")
    lines = head.findall(f"{SVG}text")
    assert 1 <= len(lines) <= 2
    assert all(400 <= float(t.get("y")) <= 535 and t.get("text-anchor") == "middle" for t in lines)


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


def test_recommended_for_galas_and_openings() -> None:
    assert _rank(purpose="keynote", topic="2026 年度颁奖晚宴", tone_text="舞台感")[0] == "art-deco"
    assert "art-deco" in _rank(purpose="product-launch", topic="大戏院重新开幕首演夜", tone_text="激动")[:2]


def test_not_recommended_for_training_or_boards() -> None:
    assert "art-deco" not in _rank(purpose="training", topic="上线流程", tone_text="步骤清楚")[:6]
    assert "art-deco" not in _rank(purpose="exec-report", topic="董事会季度复盘", data_density=80)[:5]
