"""M25: the movement style: one tooth is one unit, wheels really mesh, and ratios follow from the teeth."""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import deck_lint
import movement_shapes as ms
import pytest
import style_recommend
import style_registry
import style_samples
import texture_kit
from chart_kit import contrast
from page_visuals import text_width
from PIL import Image, ImageChops, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
REFERENCES = ROOT / "skill/deck-designer/references"
PAGES = REFERENCES / "exemplars/movement"
CASE = ROOT / "evals/m14/movement/meeting-notes/svg_output"
STYLE = json.loads((REFERENCES / "style-presets/movement.json").read_text("utf-8"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "data-spotlight": "content", "big-kpi": "content",
    "two-column-compare": "content", "statement": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"


def _outline(seat: ms.Seat, pinion: bool = False) -> list[ms.Point]:
    return ms.teeth(seat.x, seat.y, seat.count, seat.module, seat.turn, pinion=pinion)


def _tips(outline: list[ms.Point], seat: ms.Seat) -> int:
    """Count the teeth that are drawn, not the ones asked for."""
    far = [math.dist(p, (seat.x, seat.y)) > seat.r + 0.6 * seat.module for p in outline]
    return sum(far[i] and not far[i - 1] for i in range(len(far)))


def _clash(a: list[ms.Point], b: list[ms.Point], near: ms.Point, wide: float) -> int:
    """How many of 900 x 900 dots around ``near`` lie in both shapes."""
    def painted(shape: list[ms.Point]) -> Image.Image:
        image = Image.new("1", (900, 900), 0)
        k = 900 / wide
        ImageDraw.Draw(image).polygon([((x - near[0]) * k + 450, (y - near[1]) * k + 450) for x, y in shape], fill=1)
        return image

    return ImageChops.logical_and(painted(a), painted(b)).convert("L").histogram()[255]


def _assert_meshed(a: ms.Seat, b: ms.Seat, pinion: bool) -> None:
    assert math.dist((a.x, a.y), (b.x, b.y)) == pytest.approx(a.module * (a.count + b.count) / 2)
    first, second = _outline(a), _outline(b, pinion)
    assert (_tips(first, a), _tips(second, b)) == (a.count, b.count)
    touch = ms.at(a.x, a.y, a.r, math.atan2(b.y - a.y, b.x - a.x))
    assert _clash(first, second, touch, 8 * a.module) <= 40  # the outlines themselves may share a few dots
    reach = math.dist((a.x, a.y), (b.x, b.y))
    assert a.reach + b.reach > reach + a.module  # and they do reach into each other


# ---------------------------------------------------------------- shapes


@pytest.mark.parametrize("counts", [(24, 18, 60, 30, 16), (90, 30), (8, 120), (12, 9, 44, 36, 10, 8), (20, 20, 20)])
def test_a_wheel_has_as_many_teeth_as_its_number_and_meshes(counts: tuple[int, ...]) -> None:
    box = (60, 40, 1160, 560)
    seats = ms.fit_row(counts, box)
    assert [s.count for s in seats] == list(counts)
    assert [s.r / seats[0].r for s in seats] == pytest.approx([c / counts[0] for c in counts])
    for a, b in zip(seats, seats[1:]):
        _assert_meshed(a, b, False)
    x, y, w, h = ms.span(seats)
    assert x >= 60 - 1e-6 and y >= 40 - 1e-6 and x + w <= 1220 + 1e-6 and y + h <= 600 + 1e-6


@pytest.mark.parametrize("turns", [(1, 5, 40, 240), (1, 5, 40), (2, 7), (1, 6), (1, 7.5, 60, 480)])
def test_a_train_turns_exactly_as_often_as_asked(turns: tuple[float, ...]) -> None:
    wheels, pinions = ms.train(turns, 5.0, (300, 300))
    got = [turns[0]]
    for w, p in zip(wheels, pinions):
        got.append(got[-1] * w.count / p.count)
        _assert_meshed(w, p, True)
    assert got == pytest.approx(list(turns))
    for p, w in zip(pinions, wheels[1:]):  # a pinion sits on the shaft of the next wheel
        assert (p.x, p.y) == pytest.approx((w.x, w.y))


def test_a_wheel_turned_a_little_too_far_would_clash() -> None:
    a, b = ms.row((24, 18), (0.3,), 8.0, (200, 200))
    touch = ms.at(a.x, a.y, a.r, 0.3)
    wrong = ms.teeth(b.x, b.y, b.count, b.module, b.turn + math.pi / b.count)
    assert _clash(_outline(a), wrong, touch, 64) > 2000


def test_the_cover_movement_really_meshes() -> None:
    pairs = ms.movement(ms.Tray(), 900, 366, 560)
    assert [(a.count, b.count) for a, b in pairs] == [(96, 12), (72, 10), (60, 8)]
    for a, b in pairs:
        _assert_meshed(a, b, True)


@pytest.mark.parametrize("missing", [(), (4, 5, 6), tuple(range(4, 13))])
def test_missing_teeth_are_missing(missing: tuple[int, ...]) -> None:
    seat = ms.Seat(300, 300, 100, 5.0, 0.0)
    assert _tips(ms.teeth(300, 300, 100, 5.0, 0.0, missing=missing), seat) == 100 - len(missing)


@pytest.mark.parametrize(("values", "whole"), [((24, 18, 60, 30, 16), 148), ((3, 19), 24), ((1, 1), 2)])
def test_the_hand_passes_an_angle_that_is_the_number(values: tuple[float, ...], whole: float) -> None:
    parts = ms.swept(values, whole)
    assert [(b - a) / (2 * math.pi) for a, b in parts] == pytest.approx([v / whole for v in values])
    assert parts[0][0] == 0 and all(a[1] == pytest.approx(b[0]) for a, b in zip(parts, parts[1:]))


@pytest.mark.parametrize(("count", "done", "columns"), [(48, 46, 8), (5, 0, 5), (12, 12, 4)])
def test_one_screw_is_one(count: int, done: int, columns: int, monkeypatch: pytest.MonkeyPatch) -> None:
    drawn, screw, hole = [], ms.screw, ms.hole
    monkeypatch.setattr(ms, "screw", lambda *a, **k: drawn.append("in") or screw(*a, **k))
    monkeypatch.setattr(ms, "hole", lambda *a, **k: drawn.append("out") or hole(*a, **k))
    spots = ms.tally(ms.Tray(), count, done, (0, 0, 800, 600), columns)
    assert len({(round(a), round(b)) for a, b in spots}) == count
    assert (drawn.count("in"), drawn.count("out")) == (done, count - done)


def test_a_loose_screw_fits_its_hole() -> None:
    def extent(tray: ms.Tray, color: str) -> tuple[float, float]:
        tray.settle()
        points = [p for c, shapes in tray.layers if c == color for q in shapes for p in q]
        return tuple(max(p[i] for p in points) - min(p[i] for p in points) for i in (0, 1))

    seat, screw = ms.Tray(), ms.Tray()
    ms.hole(seat, 300, 300, 40)
    ms.loose_screw(screw, 300, 300, 40)
    assert extent(screw, ms.BLUED[0])[1] == pytest.approx(80, abs=1)  # the face of the head
    assert extent(seat, "#1B2430")[1] == pytest.approx(80, abs=1)
    assert extent(seat, "#0B1017")[1] == pytest.approx(0.92 * 40, abs=1)  # the thread below it


def test_a_tray_cuts_off_at_its_edge() -> None:
    tray = ms.Tray((100, 100, 200, 150))
    ms.wheel(tray, 200, 200, 60, 8.0)
    tray.settle()
    points = [p for _, shapes in tray.layers for q in shapes for p in q]
    assert min(p[0] for p in points) >= 100 - 1e-6 and max(p[0] for p in points) <= 300 + 1e-6
    assert min(p[1] for p in points) >= 100 - 1e-6 and max(p[1] for p in points) <= 250 + 1e-6


@pytest.mark.parametrize("draw", [
    lambda t: ms.teeth(0, 0, 5, 4), lambda t: ms.teeth(0, 0, 12.5, 4), lambda t: ms.teeth(0, 0, True, 4),
    lambda t: ms.fit_row((20,), (0, 0, 900, 500)), lambda t: ms.fit_row((20, 7), (0, 0, 900, 500)), lambda t: ms.fit_row((20, 121), (0, 0, 900, 500)), lambda t: ms.fit_row((20, 30), (0, 0, 90, 50)), lambda t: ms.row((60, 8, 60), (1.0, -1.0), 5), lambda t: ms.row((20, 30), (0, 0), 5),
    lambda t: ms.train((1,)), lambda t: ms.train((5, 1)), lambda t: ms.train((0, 4)), lambda t: ms.train((1, 1.2)), lambda t: ms.train((1, 40)), lambda t: ms.train((1, math.pi)), lambda t: ms.train((1, 2, 4, 8, 16, 32)),
    lambda t: ms.swept((), 10), lambda t: ms.swept((3, 0), 10), lambda t: ms.swept((6, 6), 10), lambda t: ms.sweep(t, 0, 0, 200, (1, 500), 501),
    lambda t: ms.tally(t, 5, 6, (0, 0, 500, 500), 3), lambda t: ms.tally(t, 100, 5, (0, 0, 100, 100), 10),
])
def test_impossible_movements_are_explained(draw) -> None:
    with pytest.raises(ms.MovementError, match=r"[\u4e00-\u9fff]"):
        draw(ms.Tray())


# ---------------------------------------------------------------- materials


def _render(**raw) -> str:
    return texture_kit.render({"id": "texture-diagram", "box": [40, 40, 1200, 620], **raw}, STYLE)


def _items(*values: float) -> list[dict]:
    return [{"name": f"第{i}道", "value": v} for i, v in enumerate(values, 1)]


@pytest.mark.parametrize(("material", "values"), [("gearing", (24, 60, 30)), ("drivetrain", (1, 5, 40)), ("handsweep", (24, 60, 30))])
def test_materials_name_every_part_and_mark_one(material: str, values: tuple[int, ...]) -> None:
    words = list(ET.fromstring(_render(material=material, unit="分", focus=2, items=_items(*values))).iter("text"))
    assert [w.text for w in words] == [t for i, v in enumerate(values, 1) for t in (f"{v} 分", f"第{i}道")]
    assert [w.get("fill") for w in words[::2]] == [STYLE["palette"][c] for c in ("text", "accent", "text")]


def test_materials_hand_on_their_numbers(monkeypatch: pytest.MonkeyPatch) -> None:
    seen, fit, train, sweep = [], ms.fit_row, ms.train, ms.sweep
    monkeypatch.setattr(ms, "fit_row", lambda counts, *a, **k: seen.append(tuple(counts)) or fit(counts, *a, **k))
    monkeypatch.setattr(ms, "train", lambda turns, *a, **k: seen.append(tuple(turns)) or train(turns, *a, **k))
    monkeypatch.setattr(ms, "sweep", lambda t, x, y, r, values, whole, *a, **k: seen.append((*values, whole)) or sweep(t, x, y, r, values, whole, *a, **k))
    _render(material="gearing", items=_items(1200, 3000), per=100)
    _render(material="drivetrain", items=_items(1, 6))
    _render(material="handsweep", items=_items(3, 9), whole=24)
    _render(material="handsweep", items=_items(3, 9))
    assert seen == [(12, 30), (1, 6), (1, 6), (3, 9, 24), (3, 9, 12)]


@pytest.mark.parametrize("material", ["gearing", "drivetrain", "handsweep"])
def test_materials_stay_in_their_box(material: str) -> None:
    values = (8, 60, 9, 40) if material != "drivetrain" else (1, 5, 40, 240)
    root = ET.fromstring(_render(material=material, items=_items(*values), box=[100, 60, 1080, 560]))
    points = [(float(a), float(b)) for e in root.iter("path") for a, b in re.findall(r"(-?[\d.]+) (-?[\d.]+)", e.get("d"))]
    assert min(p[0] for p in points) >= 99 and max(p[0] for p in points) <= 1181
    assert min(p[1] for p in points) >= 59 and max(p[1] for p in points) <= 621
    for word in root.iter("text"):
        half = text_width(word.text, float(word.get("font-size")), bold=True) / (2 if word.get("text-anchor") == "middle" else 1)
        at = float(word.get("x"))
        assert at + half <= 1181 and float(word.get("y")) <= 621
        assert word.get("text-anchor") != "middle" or at - half >= 99


@pytest.mark.parametrize("raw", [
    {"material": "gearing"}, {"material": "gearing", "items": _items(30)}, {"material": "gearing", "items": _items(30, 0)}, {"material": "gearing", "items": _items(30, 12.5)}, {"material": "gearing", "items": _items(30, 500)}, {"material": "gearing", "items": _items(30, 25), "per": 10}, {"material": "gearing", "items": _items(*[12] * 7)}, {"material": "gearing", "items": _items(30, 20), "focus": 3}, {"material": "gearing", "items": _items(30, 20), "focus": True}, {"material": "gearing", "items": _items(30, 20), "box": [0, 0, 900, 150]},
    {"material": "gearing", "items": [{"name": "很长很长很长很长很长很长的名字", "value": v} for v in (12, 9, 14)], "box": [0, 0, 700, 400]},
    {"material": "drivetrain"}, {"material": "drivetrain", "items": _items(3)}, {"material": "drivetrain", "items": _items(5, 3)}, {"material": "drivetrain", "items": _items(1, 50)}, {"material": "drivetrain", "items": _items(1, 5), "box": [0, 0, 300, 180]},
    {"material": "handsweep"}, {"material": "handsweep", "items": _items(3)}, {"material": "handsweep", "items": _items(3, 0)}, {"material": "handsweep", "items": _items(3, 9), "whole": 10}, {"material": "handsweep", "items": _items(1, 900)}, {"material": "handsweep", "items": _items(3, 9), "box": [0, 0, 300, 300]},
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
    assert len(list(CASE.glob("*.svg"))) == 7


@pytest.mark.parametrize("page", [*PAGES.glob("*.svg"), *CASE.glob("*.svg")], ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_pages_are_flat_and_can_be_projected(page: Path) -> None:
    source = page.read_text("utf-8")
    root = ET.fromstring(source)
    assert len(source.encode()) <= 480_000
    assert sum(e.tag.removeprefix(SVG) in {"path", "rect", "circle"} for e in root.iter()) <= 300
    assert not any(e.tag.removeprefix(SVG) in {"filter", "image", "clipPath", "mask", "radialGradient", "linearGradient"} for e in root.iter())
    assert all(float(t.get("font-size")) >= 22 for t in root.iter(f"{SVG}text"))


@pytest.mark.parametrize("page", [*PAGES.glob("*.svg"), *CASE.glob("*.svg")], ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_ruby_words_are_few_and_blue_is_never_for_words(page: Path) -> None:
    words = list(ET.parse(page).getroot().iter(f"{SVG}text"))
    assert sum(w.get("fill") in {ms.RUBY, ms.GLOW} for w in words) <= 2
    assert {w.get("fill") for w in words} <= {ms.INK, ms.WHITE, ms.RUBY, ms.GLOW}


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
    board = {"deck": "movement", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- samples and recommendation


@pytest.mark.parametrize("title", ["一齿不差", "声屿 Aria", "急诊分诊", "错误率，千分之一", "老城区供水管网改造的三年账本与下一步安排", "What a Night Shift Taught Us About Asking for Help"])
def test_cover_titles_are_whole_and_clear_of_the_movement(title: str) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title=title, subtitle="副题", kicker="", content_heading="三件事", points=("一", "二", "三"))
    root = ET.fromstring(style_samples._flagship_movement_cover(STYLE, sample))
    line = next(t for t in root.iter(f"{SVG}text") if "".join(t.itertext()).replace(" ", "").replace("\n", "") == title.replace(" ", ""))
    size, left = float(line.get("font-size")), float(line.get("x"))
    assert all(left + text_width(part, size, bold=True) <= 490 for part in (line.text, *(t.text for t in line)) if part and part.strip())


@pytest.mark.parametrize("points", [("一件",), ("一", "二"), ("一", "二", "三")])
def test_the_list_sample_takes_one_to_three_points(points: tuple[str, ...]) -> None:
    sample = style_samples.SampleContent(language="zh-CN", title="题", subtitle="副题", kicker="", content_heading="要做的事", points=points)
    root = ET.fromstring(style_samples._flagship_movement_media(STYLE, sample))
    assert {g.get("id") for g in root.iter(f"{SVG}g")} >= {f"point-{i}" for i in range(1, len(points) + 1)}


def test_words_can_be_read_by_day_and_night() -> None:
    colors = STYLE["palette"]
    assert all(contrast(colors[c], colors["bg"]) >= 4.5 for c in ("text", "muted", "accent"))
    assert contrast(ms.WHITE, ms.NIGHT) >= 7 and contrast(ms.GLOW, ms.NIGHT) >= 4.5


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["一条眼镜配制线的节拍", "精密制造的一年", "总装车间的工时去了哪里", "交付周期从九天到三天", "What our assembly line taught us about takt"])
def test_recommended_for_the_beat_of_a_line(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "movement"


def test_does_not_push_others_aside() -> None:
    assert "movement" in style_registry.flagships()
    for topic, first in (("工厂六十周年纪念", "woodcut"), ("一座园子改了参观路线", "garden"), ("年度战略聚焦：只做一件", "caisson"), ("办事大厅的流程优化", "metro"), ("两个系统的对接与上线流程", "tenon"), ("一家百年银行的信用", "guilloche"), ("一位漆器匠人的慢工细活", "nacre")):
        assert _rank(purpose="keynote", topic=topic)[0] == first
    assert _rank(purpose="training", topic="设备安装操作指南", tone_text="步骤清楚")[0] == "clear-manual"
    for facts in ({"purpose": "exec-report", "topic": "董事会季度经营复盘"}, {"purpose": "keynote", "topic": "小学生的春天", "tone_text": "温暖"}):
        assert "movement" not in _rank(**facts)[:5]
