"""M13 PR L: one page in several compositions, and the user's own pictures."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import asset_plan
import composition
import engine
import image_pipeline
import page_variants
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "samples" / "async-essay"


def _svg(*groups: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720">'
        '<rect id="bg" data-pptx-role="background" x="0" y="0" width="1280" height="720" fill="#F5F0E6"/>'
        + "".join(groups) + "</svg>"
    )


def _text(unit: str, x: int, y: int, size: int, text: str, width: int = 500) -> str:
    return (
        f'<g id="{unit}" data-pptx-bounds="{x} {y - size} {width} {size * 2}">'
        f'<text x="{x}" y="{y}" font-family="Arial" font-size="{size}" fill="#1B1917">{text}</text></g>'
    )


LEFT = _svg(_text("headline", 84, 200, 80, "Slow 12"), _text("note", 84, 420, 24, "stop here"))
RIGHT = _svg(_text("headline", 700, 600, 80, "Slow 12"), _text("note", 84, 120, 24, "stop here"))


@pytest.fixture
def deck(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    target = tmp_path / "deck"
    (target / "svg_output").mkdir(parents=True)
    style = json.loads((SAMPLE / "style.json").read_text(encoding="utf-8"))
    motion = {"transition": "default", "units": [{"id": "headline", "role": "hero"}, {"id": "note", "role": "support"}]}
    pages = [("01_cover", "cover", "cover-hero"), ("02_a", "content", "statement"), ("03_t", "content", "table-matrix")]
    slides = [
        {"id": i, "archetype": a, "role": r, "density": "breathing", "message": f"m {i}", "motion": motion, "images": []}
        for i, r, a in pages
    ]
    (target / "style.json").write_text(json.dumps(style), encoding="utf-8")
    (target / "storyboard.json").write_text(json.dumps({"slides": slides}), encoding="utf-8")
    monkeypatch.setattr(page_variants.deck_lint, "lint_deck", lambda *a, **k: type("R", (), {"findings": []})())
    monkeypatch.setattr(page_variants.engine, "quality_check", lambda d: {"ok": True})
    return target


def _drafts(deck: Path, slide_id: str, *svgs: str) -> dict:
    page_variants.prepare(deck, slide_id, 2)
    page = next(p for p in json.loads((deck / "variants/plan.json").read_text())["pages"] if p["slide_id"] == slide_id)
    for draft, svg in zip(page["drafts"], svgs):
        (deck / "variants" / draft["file"]).write_text(svg, encoding="utf-8")
    page_variants.check_pages(deck, [page], shoot=False)
    return page


def test_default_pages_are_the_cover_and_core_pages_with_known_compositions(deck: Path) -> None:
    result = page_variants.prepare(deck, None, 3)
    assert [p["slide_id"] for p in result["pages"]] == ["01_cover", "02_a"]
    for page in result["pages"]:
        ids = [d["composition"] for d in page["drafts"]]
        assert 2 <= len(ids) == len(set(ids)) <= 3
        brief = (deck / "variants" / page["slide_id"] / "brief.md").read_text(encoding="utf-8")
        assert all(d["file"] in brief for d in page["drafts"]) and "`headline`" in brief


def test_photo_compositions_are_a_last_resort_without_a_photo(deck: Path) -> None:
    slides = json.loads((deck / "storyboard.json").read_text())["slides"]
    style = {"preset": "editorial-magazine"}
    statement = page_variants.pick_compositions(slides, 1, {}, style, 2)
    assert len(statement) == 2 and all("media" not in c.zones for c, _ in statement)
    cover = page_variants.pick_compositions(slides, 0, {}, style, 3)
    assert len(cover) >= 2 and not any(c.centered for c, _ in cover)
    assert all("没有照片" in why for c, why in cover if "media" in c.zones)


def test_present_composition_and_page_become_the_first_draft(deck: Path) -> None:
    board = json.loads((deck / "storyboard.json").read_text())
    last = composition.CATALOG["statement"][-1].id
    board["slides"][1]["composition"] = last
    (deck / "storyboard.json").write_text(json.dumps(board))
    (deck / "svg_output/02_a.svg").write_text(LEFT)
    page = page_variants.prepare(deck, "02", 2)["pages"][0]
    assert page["drafts"][0]["composition"] == last
    assert (deck / "variants" / page["drafts"][0]["file"]).read_text() == LEFT


def test_unsupported_archetype_is_reported(deck: Path) -> None:
    result = page_variants.prepare(deck, "03", 3)
    assert not result["ok"] and result["skipped"][0]["slide_id"] == "03_t"


@pytest.mark.parametrize(
    ("second", "expected"),
    [
        (RIGHT, None),
        (LEFT, "太像"),
        (RIGHT.replace("12", "13"), "数字 12、13"),
        (RIGHT.replace("stop here", "stop"), "少了“"),
        (RIGHT.replace('id="note"', 'id="other"'), "缺少元素：note"),
        ("<svg", "无法解析"),
    ],
)
def test_draft_problems(deck: Path, second: str, expected: str | None) -> None:
    first, later = _drafts(deck, "02_a", LEFT, second)["drafts"]
    assert first["problems"] == []
    assert (later["problems"] == []) if expected is None else (expected in "".join(later["problems"]))


def test_engine_gate_blocks_a_draft(deck: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    report = deck / "report.json"
    report.write_text(json.dumps({"categories": {"blocking": {"issues": [{"message": "too wide"}]}}}))
    monkeypatch.setattr(
        page_variants.engine, "quality_check", lambda d: {"ok": False, "report": str(report), "stderr": ""}
    )
    assert _drafts(deck, "02_a", LEFT, RIGHT)["drafts"][0]["problems"] == ["导出会失败：too wide"]


def test_choose_writes_back_and_archives(deck: Path) -> None:
    (deck / "svg_output/02_a.svg").write_text("<svg>old</svg>")
    page = _drafts(deck, "02_a", LEFT, RIGHT)
    done = page_variants.choose(deck, ["02=b"])
    assert (deck / "svg_output/02_a.svg").read_text() == RIGHT
    slide = json.loads((deck / "storyboard.json").read_text())["slides"][1]
    assert slide["composition"] == page["drafts"][1]["composition"]
    archive = deck / done["chosen"][0]["archive"]
    assert (archive / "previous.svg").read_text() == "<svg>old</svg>"
    assert (archive / Path(page["drafts"][0]["file"]).name).read_text() == LEFT
    assert not (deck / "variants/02_a").exists()
    assert [p.name for p in (deck / "svg_output").iterdir()] == ["02_a.svg"]


def test_choose_changes_nothing_when_one_pick_is_bad(deck: Path) -> None:
    _drafts(deck, "02_a", LEFT, RIGHT)
    _drafts(deck, "01_cover", LEFT)  # B is not drawn
    before = (deck / "storyboard.json").read_text()
    for picks in (["02=A", "01=B"], ["02=Z"], ["02=A", "02=B"]):
        with pytest.raises(ValueError):
            page_variants.choose(deck, picks)
    assert (deck / "storyboard.json").read_text() == before
    assert not (deck / "svg_output/02_a.svg").exists()


def test_real_page_passes_the_real_checks_and_renders(tmp_path: Path) -> None:
    deck = tmp_path / "deck"
    shutil.copytree(SAMPLE, deck, ignore=shutil.ignore_patterns("exports", "backup", "candidates", "snapshots"))
    ids = [s["id"] for s in json.loads((deck / "storyboard.json").read_text())["slides"]]
    page = page_variants.prepare(deck, "01", 2)["pages"][0]
    first = deck / "variants" / page["drafts"][0]["file"]
    if not first.exists():
        shutil.copy2(deck / "svg_output" / f"{ids[0]}.svg", first)
    result = page_variants.render(deck, None)
    drawn, missing = result["pages"][0]["drafts"]
    assert drawn["problems"] == [] and (deck / "variants" / drawn["png"]).is_file()
    assert "还没有画" in missing["problems"][0] and not result["ok"]
    page_html = Path(result["index"]).read_text(encoding="utf-8")
    assert drawn["png"] in page_html and "还没有画面" in page_html


# ------------------------------------------------------------------ the user's own pictures


@pytest.fixture
def photo_deck(deck: Path) -> Path:
    board = json.loads((deck / "storyboard.json").read_text())
    board["slides"][0]["images"] = [
        {"id": "hero", "role": "cover", "kind": "photo", "aspect": "16:9"},
        {"id": "thing", "role": "decor", "kind": "cutout", "aspect": "1:1"},
    ]
    for slide in board["slides"]:
        slide["title"] = slide["message"]
    (deck / "storyboard.json").write_text(json.dumps(board))
    (deck / "sources/doc_files").mkdir(parents=True)
    Image.new("RGB", (1600, 1200), "#3366CC").save(deck / "sources/doc_files/photo.png")
    Image.new("RGB", (64, 64), "#3366CC").save(deck / "sources/doc_files/icon.png")
    return deck


def test_only_large_source_pictures_are_listed(photo_deck: Path) -> None:
    assert asset_plan.find_originals(photo_deck) == [
        {"path": "sources/doc_files/photo.png", "width": 1600, "height": 1200}
    ]


def test_original_fills_the_slot_and_is_never_sent(photo_deck: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(image_pipeline.validate, "validate_data", lambda *a: type("V", (), {"ok": True, "errors": []})())
    result = image_pipeline.use_original(photo_deck, "hero", "sources/doc_files/photo.png")
    assert result["size"] == [1600, 900]  # cropped to the slot, never enlarged
    with Image.open(photo_deck / "images/hero.jpg") as image:
        assert max(abs(a - b) for a, b in zip(image.getpixel((800, 450)), (0x33, 0x66, 0xCC))) <= 4
    assert [i.image_id for i in image_pipeline.build_image_plan(photo_deck)] == ["thing"]
    assert [i for i, _ in asset_plan.slot_problems(photo_deck)] == ["thing"]
    with pytest.raises(ValueError, match="透明"):
        image_pipeline.use_original(photo_deck, "thing", "sources/doc_files/photo.png")
    with pytest.raises(ValueError, match="没有图片位"):
        image_pipeline.use_original(photo_deck, "nope", "sources/doc_files/photo.png")


def test_command_line(deck: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert engine.main(["page-variants", str(deck), "--slides", "02", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["pages"][0]["slide_id"] == "02_a"
