"""Line breaks, colour keys and type size by venue (M19)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skill/deck-designer/scripts"))

import deck_lint  # noqa: E402
import page_visuals  # noqa: E402
import reading_checks as rc  # noqa: E402
from validate import validate_data  # noqa: E402

PAGES = sorted((ROOT / "skill/deck-designer/references/exemplars").glob("*/*.svg"))
CASES = ROOT / "evals/m14"


@pytest.mark.parametrize(
    ("rows", "kinds"),
    [
        (["整扇窗", "，只差三块"], ["punctuation_first"]),
        (["他说“", "先认一块”"], ["punctuation_last"]),
        (["退货率降了 30", "% 左右"], ["split_number"]),
        (["一共 1,", "200 单"], ["split_number"]),
        (["服务器周五前修", "好"], ["lonely_character"]),
        (["整扇窗，", "只差三块"], []),
        (["2025 ", "30 天"], []),  # two separate numbers
        (["门", "挪", "走", "了"], []),  # a vertical title
        (["一行，"], []),
    ],
)
def test_line_breaks(rows: list[str], kinds: list[str]) -> None:
    assert [kind for kind, _ in rc.line_break_issues(rows)] == kinds


def test_rows_follow_the_tspans() -> None:
    text = ET.fromstring(
        '<text y="100"><tspan x="0" dy="0">第一行，</tspan><tspan x="0" dy="38">第二</tspan><tspan font-size="40">行</tspan></text>'
    )
    assert rc.text_rows(text, 24) == ["第一行，", "第二行"]
    by_y = ET.fromstring('<text y="100"><tspan x="0" y="100">一</tspan><tspan x="0" y="140">二</tspan></text>')
    assert rc.text_rows(by_y, 24) == ["一", "二"]


@pytest.mark.parametrize(
    ("text", "named", "cued"),
    [
        ("一格是一单，红色是发错的；与上年同期对比", {"红"}, set()),
        ("石绿是街道出的，灰的有裂纹，还没换", {"绿"}, {"灰"}),
        ("带斜纹的红格是发错的", set(), {"红"}),
        ("红果是头一回盈利", set(), set()),  # a berry has its own shape
        ("为了这片绿地", set(), set()),
    ],
)
def test_colour_names_in_a_key(text: str, named: set[str], cued: set[str]) -> None:
    assert rc.named_colours(text) == (named, cued)


def test_red_and_green_need_a_second_cue_but_red_and_blue_do_not() -> None:
    text = ["红色是发错的"]
    assert rc.colour_key_issues(text, {"#E2452C": 400, "#1F6A4B": 90000})
    assert not rc.colour_key_issues(text, {"#E2452C": 400, "#1F35E0": 90000})
    assert not rc.colour_key_issues(["带缺口的红格是发错的"], {"#E2452C": 400, "#1F6A4B": 90000})


@pytest.mark.parametrize("page", ["papercut/case-study/svg_output/07_result", "pixel/training/svg_output/02_incidents"])
def test_pages_a_colour_blind_reader_cannot_use_are_caught(page: str) -> None:
    findings: list = []
    deck_lint._check_colour_key(ET.parse(CASES / f"{page}.svg").getroot(), "x", findings)
    assert [f.code for f in findings] == ["COLOUR_ONLY_KEY"]


def test_every_exemplar_reads_well() -> None:
    for page in PAGES:
        findings: list = []
        root = ET.parse(page).getroot()
        deck_lint._check_line_breaks(root, page.stem, findings)
        deck_lint._check_colour_key(root, page.stem, findings)
        assert not findings, (page, findings[0].message)


def test_painted_areas_count_shapes_and_lines_and_skip_the_background() -> None:
    root = ET.fromstring(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720">'
        '<rect id="bg" data-pptx-role="background" width="1280" height="720" fill="#FFFFFF"/>'
        '<rect width="10" height="20" fill="#FF0000"/><path d="M0 0L10 0L10 10L0 10ZM20 0L30 0L30 10Z" fill="#00FF00"/>'
        '<line x1="0" y1="0" x2="100" y2="0" stroke="#0000FF" stroke-width="4"/></svg>'
    )
    assert page_visuals.painted_areas(root) == {"#FF0000": 200.0, "#00FF00": 150.0, "#0000FF": 400.0}


def _deck(tmp_path: Path, venue: str | None) -> Path:
    (tmp_path / "svg_output").mkdir()
    (tmp_path / "svg_output/01_a.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720">'
        '<rect id="bg" data-pptx-role="background" width="1280" height="720" fill="#FFFFFF"/>'
        '<g id="body"><text x="64" y="300" font-size="22" fill="#111111">这一句是写给最后一排的人看的</text></g>'
        '<g id="footer" data-pptx-role="footer"><text x="64" y="692" font-size="20" fill="#111111">一格是一单</text></g></svg>',
        encoding="utf-8",
    )
    (tmp_path / "storyboard.json").write_text(json.dumps({"slides": [{"id": "01_a"}]}), encoding="utf-8")
    delivery = {"mode": "presenter", "software": "Keynote"} | ({"venue": venue} if venue else {})
    (tmp_path / "brief.json").write_text(json.dumps({"delivery": delivery}), encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize(("venue", "count"), [(None, 0), ("screen", 0), ("room", 2), ("hall", 2)])
def test_type_size_follows_the_venue(tmp_path: Path, venue: str | None, count: int) -> None:
    found = [f for f in deck_lint.lint_deck(_deck(tmp_path, venue)).findings if f.code == "VENUE_FONT_SIZE"]
    assert sum(f.details["count"] for f in found) == count


def test_brief_accepts_a_known_venue_only() -> None:
    brief = json.loads((CASES / "pixel/training/brief.json").read_text(encoding="utf-8"))
    brief["delivery"]["venue"] = "room"
    assert validate_data("brief", brief).ok
    brief["delivery"]["venue"] = "stadium"
    assert not validate_data("brief", brief).ok


def test_rule_texts_agree_with_the_linter() -> None:
    """Four numbers used to differ between the rule files."""
    refs = ROOT / "skill/deck-designer/references"
    checklist = (refs / "qa-checklist.md").read_text(encoding="utf-8")
    assert "不超过 28 个中文字" in checklist and "34 个中文字" not in checklist
    assert f"字号 ≥{deck_lint.DEFAULT_LINT_CONFIG['min_caption_px']:g}px" in checklist
    assert f"< {deck_lint.DEFAULT_LINT_CONFIG['min_body_px']:g}px）" in (refs / "visual-review.md").read_text(encoding="utf-8")
    for code in ("LINE_BREAK", "COLOUR_ONLY_KEY", "VENUE_FONT_SIZE"):
        assert f"| `{code}` |" in checklist
