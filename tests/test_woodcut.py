"""M14 PR N4: the woodcut style: black that nobody touched, light the knife cut out, one spot of red."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import chart_kit
import deck_lint
import pytest
import style_recommend
import style_registry
import texture_kit
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "skill/deck-designer/references/exemplars/woodcut"
STYLE = style_registry.read_preset("woodcut")
KIT = json.loads((ROOT / "skill/deck-designer/references/style-presets/woodcut.json").read_text("utf-8"))["kit"]
PAPER, INK, RED = (STYLE["palette"][k] for k in ("bg", "text", "accent"))
ORDER = {
    "cover-hero": "cover", "section-break": "section", "statement": "content", "big-kpi": "content",
    "data-spotlight": "content", "two-column-compare": "content", "process-flow": "content", "closing-cta": "ending",
}
SVG = "{http://www.w3.org/2000/svg}"
BOX = [84, 200, 900, 300]


def _parts(raw: dict, style: dict = STYLE) -> list[tuple[str, list[list[tuple[float, float]]]]]:
    """Each path as (colour, pieces); a piece is every point the path names."""
    group = ET.fromstring(texture_kit.render({"material": "carve", "box": BOX, **raw}, style))
    found = []
    for path in group.iter("path"):
        pieces = []
        for piece in filter(None, path.get("d").split("M")):
            numbers = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", piece)]
            pieces.append(list(zip(numbers[::2], numbers[1::2])))
        found.append((path.get("fill"), pieces))
    return found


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


def test_one_red_spot_at_most_and_never_in_words() -> None:
    allowed = {PAPER, INK, RED, KIT["chart"]["context_line"]}
    for page in PAGES.glob("*.svg"):
        root = ET.parse(page).getroot()
        colors = [e.get(k).upper() for e in root.iter() for k in ("fill", "stroke") if e.get(k, "none") != "none"]
        assert set(colors) <= allowed, page.stem
        assert colors.count(RED) <= 1, page.stem
        assert RED not in {e.get("fill") for tag in ("text", "tspan") for e in root.iter(SVG + tag)}, page.stem


def test_exemplar_deck_has_no_findings(tmp_path: Path) -> None:
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "style.json").write_text(json.dumps(STYLE, ensure_ascii=False), "utf-8")
    slides = []
    for number, (name, role) in enumerate(ORDER.items(), 1):
        slide = f"{number:02d}_{name}"
        shutil.copy(PAGES / f"{name}.svg", tmp_path / "svg_output" / f"{slide}.svg")
        root = ET.parse(PAGES / f"{name}.svg").getroot()
        ids = [g.get("id") for g in root.findall(f"{SVG}g") if g.get("data-pptx-role") not in {"footer", "background"} and g.get("id") != "footer"]
        slides.append({
            "id": slide, "role": role, "archetype": name, "message": name, "content": {}, "hierarchy": ids, "images": [],
            "density": "anchor" if role != "content" else "breathing",
            "motion": {"units": [{"id": i, "role": "hero" if not n else "secondary"} for n, i in enumerate(ids)], "transition": "default"},
        })
    board = {"deck": "woodcut", "canvas": "ppt169", "language": "zh-CN", "motion_language": "claude", "slides": slides}
    (tmp_path / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), "utf-8")
    assert [f.to_dict() for f in deck_lint.lint_deck(tmp_path, craft=True).findings] == []


# ---------------------------------------------------------------- the knife


@pytest.mark.parametrize("raw", [{"pattern": "light"}, {"pattern": "light", "from": [0.1, 0.9], "lit": 1}, {"pattern": "tally", "count": 41}])
@pytest.mark.parametrize("box", [BOX, [700, 0, 580, 720]])
def test_the_knife_stays_inside_the_block(raw: dict, box: list[int]) -> None:
    x, y, w, h = box
    colour, cuts = _parts({**raw, "box": box})[1]
    assert colour == PAPER
    # a cut is start, control, end, control, start: the ink reaches half way to a control point
    for a, c1, b, c2, _ in cuts:
        bellies = [tuple((a[i] + 2 * c[i] + b[i]) / 4 for i in (0, 1)) for c in (c1, c2)]
        assert all(x < px < x + w and y < py < y + h for px, py in (a, b, *bellies))


@pytest.mark.parametrize(("count", "every", "long"), [(41, 10, 4), (12, 5, 2), (100, 10, 10)])
def test_a_tally_can_be_counted(count: int, every: int, long: int) -> None:
    (_, cuts), = _parts({"pattern": "tally", "count": count, "every": every, "box": [84, 200, 1112, 200]})[1:]
    assert len(cuts) == count
    spans = [(min(p[0] for p in c), max(p[0] for p in c)) for c in cuts]
    assert all(a[1] < b[0] for a, b in zip(spans, spans[1:])), "neighbouring cuts must not touch"
    heights = [max(p[1] for p in c) - min(p[1] for p in c) for c in cuts]
    assert sum(h > 150 for h in heights) == long


def test_more_light_means_more_cutting() -> None:
    amounts = [len(_parts({"pattern": "light", "lit": lit})[1][1]) for lit in (0.2, 0.5, 1.0)]
    assert amounts[0] < amounts[1] < amounts[2]


def test_light_has_exactly_one_red_lamp() -> None:
    parts = _parts({"pattern": "light"})
    assert [colour for colour, _ in parts] == [INK, PAPER, RED]
    assert len(parts[2][1]) == 1


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"pattern": "light", "lit": 0}, "lit"),
        ({"pattern": "light", "from": [0, 1]}, "0.1–0.9"),
        ({"pattern": "tally"}, "3–100"),
        ({"pattern": "tally", "count": 101}, "3–100"),
        ({"pattern": "tally", "count": 100, "box": [84, 200, 600, 200]}, "太挤"),
        ({"pattern": "tally", "count": 10, "every": 1}, "every"),
        ({"pattern": "waves"}, "rings、lines、light 或 tally"),
    ],
)
def test_impossible_carvings_are_explained(raw: dict, message: str) -> None:
    with pytest.raises(texture_kit.TextureError, match=message):
        _parts(raw)


@pytest.mark.parametrize("preset", style_registry.flagships())
def test_carving_can_be_seen_in_every_style(preset: str) -> None:
    for raw in ({"pattern": "light"}, {"pattern": "tally", "count": 20}):
        (block, _), (cuts, _) = _parts(raw, style_registry.read_preset(preset))[:2]
        assert chart_kit.contrast(block, cuts) >= 3


def test_charts_are_black_wood_with_one_red_bar() -> None:
    theme = chart_kit.build_theme(STYLE)
    assert (theme.accent, theme.context, theme.texture) == (RED, INK, "carve")


# ---------------------------------------------------------------- recommendation


def _rank(**facts) -> list[str]:
    return [s.preset for s in style_recommend.recommend(style_recommend.Facts(**facts))]


@pytest.mark.parametrize("topic", ["北角灯塔守灯人口述史展览", "老工人往事：一座矿山的历史", "An oral history of the harbour"])
def test_recommended_for_people_and_history(topic: str) -> None:
    assert _rank(purpose="keynote", topic=topic)[0] == "woodcut"


def test_not_recommended_for_the_board_or_dense_data() -> None:
    assert "woodcut" not in _rank(purpose="exec-report", topic="董事会：历史业绩复盘", tone_text="克制", data_density=70)[:3]
    assert "woodcut" not in _rank(purpose="product-launch", topic="新款耳机发布")[:3]


@pytest.mark.parametrize(
    ("topic", "told"),
    [
        ("A history of the harbour", True),
        ("Harbour Histories", True),
        ("The Historic Mill", True),
        ("Version history and the history of the mill", True),
        ("Order History redesign", False),
        ("Git-history cleanup", False),
        ("Historical data platform", False),
    ],
)
def test_english_history_is_a_story_not_a_log(topic: str, told: bool) -> None:
    rule = next(r for r in style_recommend.RULES if r.id == "history")
    assert rule.test(style_recommend.Facts(topic=topic)) is told
    if told:
        assert _rank(purpose="keynote", topic=topic)[0] == "woodcut"
