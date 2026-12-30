"""M14 PR M: a company's colour, fonts and logo on a flagship style."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

import asset_plan
import brand_apply
import chart_kit
import deck_lint
import diagram_kit
import pytest
import style_registry
import style_samples
import texture_kit
import validate
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals/m14/brand"))
import old_deck  # noqa: E402

BRIEF = json.loads((ROOT / "evals/m14/papercut/case-study/brief.json").read_text("utf-8"))
GREEN = old_deck.GREEN
BARS = {"id": "chart", "type": "bar", "box": [80, 200, 1100, 400], "categories": ["甲", "乙"], "series": [{"name": "s", "values": [3, 9]}], "focus": "乙"}


def _deck(tmp_path: Path, preset: str | None = "keynote-apple", **brand) -> Path:
    (tmp_path / "svg_output").mkdir(parents=True)
    brief = BRIEF | {"brand": {"colors": [], "fonts": [], "logo": None, **brand}}
    (tmp_path / "brief.json").write_text(json.dumps(brief, ensure_ascii=False), "utf-8")
    if preset:
        (tmp_path / "style.json").write_text(json.dumps(style_registry.read_preset(preset), ensure_ascii=False), "utf-8")
    return tmp_path


def _read(path: Path) -> dict:
    return json.loads(path.read_text("utf-8"))


# ---------------------------------------------------------------- old deck


@pytest.fixture(scope="module")
def old(tmp_path_factory: pytest.TempPathFactory) -> tuple[dict, Path]:
    folder = tmp_path_factory.mktemp("old")
    return brand_apply.extract(old_deck.build(folder / "旧.pptx"), folder / "brand"), folder


def test_colours_and_fonts_equal_the_file(old) -> None:
    data, _ = old
    assert data["theme_colors"] == old_deck.THEME
    assert data["theme_fonts"] == {"major_latin": "Georgia", "major_ea": "方正兰亭黑", "minor_latin": "Georgia", "minor_ea": "方正兰亭黑"}
    assert [(c["hex"], c["uses"]) for c in data["candidates"][:2]] == [(old_deck.GREEN, 4), (old_deck.AMBER, 4)]
    assert not data["office_default_theme"]


def test_the_logo_is_taken_out_byte_for_byte(old) -> None:
    data, folder = old
    (logo,) = data["logos"]
    assert logo["usable"] and logo["where"] == "母版"
    assert hashlib.sha256((folder / logo["file"]).read_bytes()).hexdigest() == logo["sha256"]
    with Image.open(folder / logo["file"]) as image:
        assert image.size == (720, 240)


def test_the_stock_office_theme_is_not_a_brand(tmp_path: Path) -> None:
    data = brand_apply.extract(old_deck.build(tmp_path / "a.pptx", themed=False), tmp_path / "brand")
    assert data["office_default_theme"]
    assert {c["hex"] for c in data["candidates"]} == {"#4F81BD", "#4472C4"}  # only what the pages really use
    assert "默认配色" in brand_apply._show_extract(data)


def test_files_that_cannot_be_read_are_explained(tmp_path: Path) -> None:
    (tmp_path / "a.pptx").write_bytes(b"not a zip")
    with pytest.raises(brand_apply.BrandError, match="另存为"):
        brand_apply.extract(tmp_path / "a.pptx", tmp_path / "b")
    with pytest.raises(brand_apply.BrandError, match="找不到"):
        brand_apply.extract(tmp_path / "none.pptx", tmp_path / "b")
    with zipfile.ZipFile(tmp_path / "x.pptx", "w") as z:
        z.writestr("ppt/presentation.xml", '<!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>')
    with pytest.raises(brand_apply.BrandError, match="不读"):
        brand_apply.extract(tmp_path / "x.pptx", tmp_path / "b")


# ---------------------------------------------------------------- colour


@pytest.mark.parametrize("preset", style_registry.flagships())
def test_only_the_accent_changes_and_words_stay_readable(preset: str) -> None:
    before = style_registry.read_preset(preset)
    if brand_apply.clash(before, GREEN):
        assert preset in {"papercut", "qinglv", "deepsea", "bookshelf", "abacus"}  # they already have a green of their own
        return
    style = brand_apply.recolour(before, GREEN)
    palette = style["palette"]
    assert validate.validate_data("style", style).ok
    assert {k: v for k, v in palette.items() if k not in ("accent", "accent_text")} == {k: v for k, v in before["palette"].items() if k not in ("accent", "accent_text")}
    assert palette["accent"] == GREEN
    assert chart_kit.contrast(palette.get("accent_text", GREEN), palette["bg"]) >= 4.5
    assert chart_kit.contrast(style["brand"]["on_color"], GREEN) >= 3
    assert before["palette"]["accent"] not in json.dumps({k: v for k, v in style.items() if k != "brand"})
    for key in ("type", "grid", "engine", "motion_language", "shape_language"):
        assert key == "shape_language" or style[key] == before[key]
    assert len(style["forbidden"]) == len(before["forbidden"])


@pytest.mark.parametrize("preset", ["clear-manual", "woodcut", "cn-launch-stage"])
def test_recolouring_twice_equals_recolouring_once(preset: str) -> None:
    style = style_registry.read_preset(preset)
    twice = brand_apply.recolour(brand_apply.recolour(style, GREEN), "#6D28D9")
    assert twice == brand_apply.recolour(style, "#6D28D9")


def test_the_words_of_the_style_follow() -> None:
    style = brand_apply.recolour(style_registry.read_preset("clear-manual"), "#6D28D9")
    assert "exactly one part in violet (#6D28D9)" in style["image_direction"]
    assert "品牌色" in style["signature_moves"][1] and "橙" not in json.dumps(style["forbidden"], ensure_ascii=False)
    shared = asset_plan.shared_direction({}, style)
    assert "orange" not in shared and "violet" in shared


@pytest.mark.parametrize(
    ("preset", "color", "why"),
    [
        ("keynote-apple", "#111111", "黑白灰"),
        ("keynote-apple", "#FFFDE0", "几乎看不见"),
        ("riso-duotone", "#0B5FFF", "太像"),
        ("papercut", "#FFC400", "大色块"),
        ("papercut", "#1F7A4B", "第二种颜色"),
        ("keynote-apple", "green", "#RRGGBB"),
    ],
)
def test_colours_that_cannot_work_are_explained(preset: str, color: str, why: str) -> None:
    with pytest.raises(brand_apply.BrandError, match=why):
        brand_apply.recolour(style_registry.read_preset(preset), color)


def test_black_first_then_the_colour_that_can_carry_emphasis() -> None:
    style = style_registry.read_preset("swiss-data")
    assert brand_apply.pick(style, ["#111111", "#0b5fff"]) == "#0B5FFF"
    with pytest.raises(brand_apply.BrandError, match="黑白灰"):
        brand_apply.pick(style, ["#111111", "#777777"])


def test_a_brand_that_is_already_the_accent_changes_nothing() -> None:
    style = style_registry.read_preset("keynote-apple")
    assert brand_apply.wear(style, [style["palette"]["accent"]]) == style


def test_the_plan_for_pictures_names_the_brand_hue(tmp_path: Path) -> None:
    deck = _deck(tmp_path, "clear-manual")
    brand_apply.apply(deck, colors=["#6D28D9"])
    (deck / "storyboard.json").write_text('{"slides": [{"id": "01_a", "archetype": "cover-hero"}]}', "utf-8")
    assert "orange" not in asset_plan.suggest_assets(deck).set_direction


def test_tools_keep_the_colour_for_areas_and_darken_words_and_lines() -> None:
    style = brand_apply.recolour(style_registry.read_preset("keynote-apple"), old_deck.AMBER)
    words = style["palette"]["accent_text"]
    chart = chart_kit.render(BARS, style).svg
    assert re.search(rf'<rect[^>]*fill="{old_deck.AMBER}"', chart)
    assert f'fill="{words}"' in chart and not re.search(rf'<text[^>]*fill="{old_deck.AMBER}"', chart)
    line = chart_kit.render(BARS | {"type": "line", "categories": ["1", "2", "3"], "series": [{"name": "a", "values": [1, 2, 3]}, {"name": "b", "values": [2, 2, 2]}], "focus": "a"}, style)
    assert old_deck.AMBER not in line.svg and words in line.svg
    natives = json.dumps(line.natives, default=str)
    assert words in natives and old_deck.AMBER not in natives
    flow = diagram_kit.SPECIMENS["process"][1]
    drawn = diagram_kit.render({"id": "diagram", "type": "process", "box": [80, 200, 1120, 380], **flow}, style).svg
    assert not re.search(rf'<t(?:ext|span)[^>]*fill="{old_deck.AMBER}"', drawn)


def test_a_darkened_focus_gives_way_to_the_exact_brand_colour() -> None:
    style = brand_apply.recolour(style_registry.read_preset("clear-manual"), GREEN)
    svg = chart_kit.render(BARS, style).svg
    assert re.search(rf'<rect[^>]*fill="{GREEN}"', svg) and f'fill="{style["palette"]["accent_text"]}"' in svg


def test_unbranded_styles_draw_as_before() -> None:
    style = style_registry.read_preset("keynote-apple")
    assert chart_kit.legible('<text fill="#0066CC">a</text>', style) == '<text fill="#0066CC">a</text>'


def test_material_follows() -> None:
    style = brand_apply.recolour(style_registry.read_preset("riso-duotone"), "#E60012")
    svg = texture_kit.render({"material": "overprint", "box": [200, 190, 880, 400]}, style)
    assert "#E60012" in svg and "#FF6452" not in svg


# ---------------------------------------------------------------- fonts


def test_fonts_that_cannot_travel_are_listed_and_never_swapped_silently(tmp_path: Path) -> None:
    deck = _deck(tmp_path)
    before = _read(deck / "style.json")["type"]
    report = brand_apply.apply(deck, fonts=["方正兰亭黑", "Georgia", "华文楷体"])
    assert _read(deck / "style.json")["type"] == before
    assert [(f["embeddable"], f["closest"]) for f in report["fonts"]] == [(False, "思源黑体"), (False, "Source Serif 4"), (False, "霞鹜文楷")]
    assert _read(deck / "brief.json")["brand"]["fonts"] == ["方正兰亭黑", "Georgia", "华文楷体"]


def test_embeddable_fonts_replace_their_script_only(tmp_path: Path) -> None:
    fonts_dir = ROOT / ".fonts"
    if not (fonts_dir / "NotoSerifSC-Regular.ttf").is_file():
        pytest.skip("local fonts are not fetched")
    style = brand_apply.set_fonts(style_registry.read_preset("swiss-data"), ["思源宋体"], fonts_dir=fonts_dir)
    for role in style["type"]["roles"].values():
        assert role["family"] == "Inter, Noto Serif SC"
    assert style["brand"]["fonts"] == [{"name": "思源宋体", "used": True, "embedded": True}]


def test_the_user_may_insist_on_a_font(tmp_path: Path) -> None:
    deck = _deck(tmp_path)
    brand_apply.apply(deck, fonts=["方正兰亭黑"], keep_fonts=True)
    style = _read(deck / "style.json")
    assert style["type"]["cjk"] == "方正兰亭黑" and "方正兰亭黑" in style["type"]["roles"]["body"]["family"]
    assert style["brand"]["fonts"] == [{"name": "方正兰亭黑", "used": True, "embedded": False}]


# ---------------------------------------------------------------- deck


def test_apply_is_all_or_nothing(tmp_path: Path) -> None:
    deck = _deck(tmp_path, "papercut")
    before = {p.name: p.read_bytes() for p in deck.glob("*.json")}
    with pytest.raises(brand_apply.BrandError):
        brand_apply.apply(deck, colors=["#FFC400"])
    with pytest.raises(brand_apply.BrandError, match="PNG"):
        brand_apply.apply(deck, colors=["#6D28D9"], logo=Path("a.emf"))
    assert {p.name: p.read_bytes() for p in deck.glob("*.json")} == before


def test_a_branded_brief_reaches_the_samples_and_the_choice(tmp_path: Path) -> None:
    deck = _deck(tmp_path, None, colors=["#FFC400"])
    result = style_samples.generate_style_samples(deck, candidates="keynote-apple,papercut", title="山禾春耕计划")
    apple, paper = result["candidates"]
    pages = "".join(Path(s["path"]).read_text("utf-8") for s in apple["slides"])
    assert "#FFC400" in pages and "#0066CC" not in pages
    assert not re.search(r'<text[^>]*fill="#FFC400"', pages)
    assert "太像" in paper["brand_notes"][0] and paper["style"]["palette"]["accent"] == "#E2452C"
    assert "太像" in (deck / "style_samples/index.html").read_text("utf-8")
    style_samples.select_style(deck, "keynote-apple")
    assert _read(deck / "style.json")["palette"]["accent"] == "#FFC400"


def test_lint_finds_what_breaks_the_brand(tmp_path: Path) -> None:
    deck = _deck(tmp_path, colors=["#6D28D9"], logo="images/brand-logo.png")
    (deck / "images").mkdir()
    (deck / "images/brand-logo.png").write_bytes(old_deck.logo())
    (deck / "storyboard.json").write_text('{"slides": [{"id": "01_a"}]}', "utf-8")
    page = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720"><rect x="1" y="1" width="9" height="9" fill="#0066cc"/><image href="../images/brand-logo.png" x="0" y="0" width="{}" height="40" preserveAspectRatio="{}"/></svg>'
    codes = lambda: sorted(f.code for f in deck_lint.lint_deck(deck).findings if f.code.startswith("BRAND"))  # noqa: E731
    (deck / "svg_output/01_a.svg").write_text(page.format(200, "none"), "utf-8")
    assert codes() == ["BRAND_COLOR_MISSING", "BRAND_LOGO_CHANGED"]
    brand_apply.apply(deck)
    assert codes() == ["BRAND_LOGO_CHANGED", "BRAND_OLD_ACCENT"]
    (deck / "svg_output/01_a.svg").write_text(page.replace("#0066cc", "#6D28D9").format(120, "xMidYMid meet"), "utf-8")
    assert codes() == []


# ---------------------------------------------------------------- logo


def _page(deck: Path, name: str, ground: str, extra: str = "") -> None:
    (deck / f"svg_output/{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720">\n  <rect width="1280" height="720" fill="{ground}"/>{extra}\n</svg>', "utf-8")


def test_the_logo_takes_an_empty_corner_and_the_version_that_can_be_seen(tmp_path: Path) -> None:
    deck = _deck(tmp_path)
    (deck / "a.png").write_bytes(old_deck.logo())
    (deck / "b.png").write_bytes(old_deck.logo(light=True))
    _page(deck, "01_a", "#F5F5F7", '<circle cx="1180" cy="80" r="60" fill="#1D1D1F"/>')
    _page(deck, "02_b", "#07090F")
    _page(deck, "03_c", "#F5F5F7")
    brand_apply.apply(deck, logo=Path("a.png"))
    pages = {p.name: p.read_bytes() for p in (deck / "svg_output").glob("*.svg")}
    with pytest.raises(brand_apply.BrandError, match="反白"):
        brand_apply.place_logo(deck, ["01", "02"])
    assert {p.name: p.read_bytes() for p in (deck / "svg_output").glob("*.svg")} == pages  # no half-finished deck
    brand_apply.apply(deck, logo_reverse=Path("b.png"))
    done = brand_apply.place_logo(deck, ["01", "02"])
    assert [(d["file"], d["corner"], d["size"]) for d in done] == [
        ("brand-logo.png", "bottom-right", [120, 40]), ("brand-logo-reverse.png", "top-right", [120, 40])]
    brand_apply.place_logo(deck, ["01"])
    assert (deck / "svg_output/01_a.svg").read_text("utf-8").count(f'id="{brand_apply.LOGO_ID}"') == 1
    assert (deck / "images/brand-logo.png").read_bytes() == old_deck.logo()
    assert brand_apply.findings(deck) == []


def test_a_logo_with_its_own_box_is_refused(tmp_path: Path) -> None:
    deck = _deck(tmp_path)
    (deck / "a.png").write_bytes(old_deck.logo(box="#FFFFFF"))
    _page(deck, "01_a", "#F5F0E6")
    brand_apply.apply(deck, logo=Path("a.png"))
    with pytest.raises(brand_apply.BrandError, match="透明底"):
        brand_apply.place_logo(deck)


def test_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    deck = _deck(tmp_path)
    assert brand_apply.main(["extract", str(deck), str(old_deck.build(tmp_path / "o.pptx"))]) == 0
    assert "没有上传" in capsys.readouterr().out
    assert brand_apply.main(["apply", str(deck), "--color", GREEN, "--fonts", "方正兰亭黑"]) == 0
    out = capsys.readouterr().out
    assert "同一色相" in out and "没有换上" in out
    assert brand_apply.main(["check", str(deck)]) == 0
    assert brand_apply.main(["apply", str(deck), "--color", "#222222"]) == 1


def test_arrow_heads_follow_a_line_that_is_darkened() -> None:
    style = {"palette": {"bg": "#FFFFFF", "accent": "#FFD400", "accent_text": "#7A5C00"}}
    head = '<marker id="a"><path d="M 0 0" fill="#FFD400"/></marker>'
    thin = chart_kit.legible(f'{head}<line stroke="#FFD400" stroke-width="3" marker-end="url(#a)"/><rect fill="#FFD400"/>', style)
    assert thin == '<marker id="a"><path d="M 0 0" fill="#7A5C00"/></marker><line stroke="#7A5C00" stroke-width="3" marker-end="url(#a)"/><rect fill="#FFD400"/>'
    thick = f'{head}<line stroke="#FFD400" stroke-width="12" marker-end="url(#a)"/>'
    assert chart_kit.legible(thick, style) == thick
