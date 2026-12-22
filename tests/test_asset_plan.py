"""PR Q: gateway check, asset suggestions, prompt safety, parallel generation and fallback."""

from __future__ import annotations

import http.server
import json
import sys
import threading
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "skill" / "deck-designer" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import asset_plan  # noqa: E402
import deck_lint  # noqa: E402
import engine  # noqa: E402
import image_pipeline  # noqa: E402
import validate  # noqa: E402

SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">{}</svg>'
PROMPT = "single frosted glass ring standing upright"


def _slide(slide_id: str, archetype: str, **extra) -> dict:
    return {
        "id": slide_id, "role": "content", "archetype": archetype, "message": "青岚咖啡的外卖增长了三成",
        "content": {}, "hierarchy": ["headline"], "density": "breathing", "images": [],
        "motion": {"units": [], "transition": "default"}, **extra,
    }


def _deck(tmp_path: Path, slides: list[dict], *, preset: str = "cn-launch-stage", imagery: str | None = "auto") -> Path:
    deck = tmp_path / "deck"
    (deck / "svg_output").mkdir(parents=True)
    style = json.loads((ROOT / f"skill/deck-designer/references/style-presets/{preset}.json").read_text("utf-8"))
    brief = json.loads((ROOT / "samples/flowos-stage/brief.json").read_text("utf-8"))
    brief.update(title="FlowOS 发布", must_keep=["外卖增长 31.5%"], language="zh-CN")
    brief.pop("imagery", None)
    if imagery:
        brief["imagery"] = imagery
    assert validate.validate_data("brief", brief).ok
    board = {"deck": "demo", "canvas": "ppt169", "motion_language": "apple", "slides": slides}
    for name, data in (("style", style), ("brief", brief), ("storyboard", board)):
        (deck / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    for slide in slides:
        (deck / "svg_output" / f"{slide['id']}.svg").write_text(SVG.format(""), encoding="utf-8")
    return deck


def _board(deck: Path) -> dict:
    return json.loads((deck / "storyboard.json").read_text("utf-8"))


def _launch() -> list[dict]:
    return [
        _slide("01_cover", "cover-hero"),
        _slide("02_data", "data-spotlight", visual={"carrier": "chart", "job": "趋势"}),
        _slide("03_kpi", "big-kpi"),
        _slide("04_kpi_chart", "big-kpi", visual={"carrier": "chart", "job": "占比"}),
        _slide("05_media", "split-media"),
        _slide("06_flow", "process-flow"),
        _slide("07_table", "table-matrix"),
        _slide("08_close", "closing-cta"),
    ]


def _image(kind: str = "cutout", **extra) -> dict:
    return {"id": "ring", "role": "hero-cutout", "kind": kind, "prompt": PROMPT, **extra}


def _gateway(base_url: str) -> dict:
    return {"backend": "openai", "model": "img-a", "cutout_model": "img-b", "base_url": base_url, "api_key": "sekret"}


@pytest.fixture
def gateway_server():
    state = {"status": 200, "models": ["img-a", "img-b"], "auth": None}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            state["auth"] = self.headers.get("Authorization")
            self.send_response(state["status"])
            self.end_headers()
            self.wfile.write(json.dumps({"data": [{"id": m} for m in state["models"]]}).encode())

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    state["url"] = f"http://127.0.0.1:{server.server_port}/v1"
    yield state
    server.shutdown()
    server.server_close()


def test_probe_reports_each_failure_without_showing_the_key(gateway_server) -> None:
    good = asset_plan.probe_gateway(_gateway(gateway_server["url"]))
    assert good.ok and gateway_server["auth"] == "Bearer sekret"

    gateway_server["models"] = ["img-a"]
    missing = asset_plan.probe_gateway(_gateway(gateway_server["url"]))
    assert not missing.ok and "img-b" in missing.problem() and "DECK_CUTOUT_MODEL" in missing.problem()

    gateway_server["status"] = 401
    denied = asset_plan.probe_gateway(_gateway(gateway_server["url"]))
    assert not denied.ok and "OPENAI_API_KEY" in denied.problem()

    gateway_server["status"] = 404  # some gateways have no model list: unknown, not broken
    assert asset_plan.probe_gateway(_gateway(gateway_server["url"])).ok

    down = asset_plan.probe_gateway(_gateway("http://user:hidden@127.0.0.1:9/v1?key=hidden"))
    assert not down.ok and "连不上" in down.problem()
    for report in (good, missing, denied, down):
        text = json.dumps(report.to_dict())
        assert "sekret" not in text and "hidden" not in text


def test_suggestions_skip_chart_pages_and_follow_style_and_choice(tmp_path: Path) -> None:
    deck = _deck(tmp_path / "stage", _launch())
    plan = asset_plan.suggest_assets(deck)
    kinds = {s.slide_id: s.kind for s in plan.suggestions}
    assert kinds == {"01_cover": "photo", "05_media": "photo", "03_kpi": "cutout", "08_close": "cutout"}
    assert plan.set_direction

    swiss = asset_plan.suggest_assets(_deck(tmp_path / "swiss", _launch(), preset="swiss-data"))
    assert swiss.suggestions and {s.kind for s in swiss.suggestions} == {"photo"}
    photos = asset_plan.suggest_assets(_deck(tmp_path / "photo", _launch(), imagery="photo-only"))
    assert {s.kind for s in photos.suggestions} == {"photo"}
    assert not asset_plan.suggest_assets(_deck(tmp_path / "none", _launch(), imagery="none")).suggestions


def test_written_suggestions_are_valid_and_wait_for_prompts(tmp_path: Path) -> None:
    deck = _deck(tmp_path, _launch())
    assert asset_plan.write_suggestions(deck, asset_plan.suggest_assets(deck)) == 4
    board = _board(deck)
    result = validate.validate_data("storyboard", board)
    assert result.ok, result.errors
    assert board["imagery"]["set_direction"]
    assert not asset_plan.suggest_assets(deck).suggestions  # budget is used up
    for image in (i for s in board["slides"] for i in s["images"]):
        image["prompt"] = PROMPT
    (deck / "filled").mkdir()
    for name in ("style.json", "brief.json"):
        (deck / "filled" / name).write_bytes((deck / name).read_bytes())
    (deck / "filled" / "storyboard.json").write_text(json.dumps(board), encoding="utf-8")
    photos = [i for i in image_pipeline.build_image_plan(deck / "filled") if i.kind == "photo"]
    assert len(photos) == 2 and not any(i.edge_fade for i in photos)  # full-canvas photos keep their edges

    called = []
    out = image_pipeline.generate_candidates(deck, image_gen_runner=lambda **kw: called.append(kw))
    assert not out.ok and not called
    assert sum("prompt" in e for e in out.errors) == 4


@pytest.mark.parametrize(
    ("prompt", "leak"),
    [
        ("FlowOS logo sculpture in glass", "FlowOS"),
        ("glass numerals showing 31.5 percent", "31.5"),
        ("玻璃杯，青岚咖啡门店", "青岚咖啡"),
        ("macro 35mm film shot of a ceramic cup", None),
        (PROMPT, None),
    ],
)
def test_prompts_must_not_quote_the_material(tmp_path: Path, prompt: str, leak: str | None) -> None:
    deck = _deck(tmp_path, [_slide("01_cover", "cover-hero", images=[_image("photo", prompt=prompt)])])
    (deck / "sources").mkdir()
    (deck / "sources" / "a.md").write_text("门店 35 家，青岚咖啡", encoding="utf-8")
    problems = asset_plan.slot_problems(deck)
    assert bool(problems) == bool(leak), problems
    if leak:
        assert leak in problems[0][1]


def test_user_choice_blocks_generation_but_old_decks_only_warn(tmp_path: Path) -> None:
    def runner(*, output_dir, filename_stem, **_) -> Path:
        out = Path(output_dir) / f"{filename_stem}.png"
        Image.new("RGB", (160, 90), (20, 30, 40)).save(out)
        return out

    slides = [_slide("01_cover", "cover-hero", images=[_image("photo", prompt="FlowOS glass")])]
    for mode in ("none", "auto"):
        blocked = image_pipeline.generate_candidates(
            _deck(tmp_path / mode, slides, imagery=mode), image_gen_runner=runner
        )
        assert not blocked.ok
    old = image_pipeline.generate_candidates(_deck(tmp_path / "old", slides, imagery=None), image_gen_runner=runner)
    assert old.ok and any("FlowOS" in w for w in old.warnings)


def test_generation_is_parallel_ordered_and_retries_once(tmp_path: Path) -> None:
    slides = [
        _slide(f"0{n}_page", "split-media", images=[_image("photo", id=f"img{n}")]) for n in (1, 2, 3)
    ]
    deck = _deck(tmp_path, slides)
    together = threading.Barrier(3, timeout=10)  # breaks unless three run at the same time
    seen: list[str] = []

    def runner(*, output_dir, filename_stem, prompt, **_) -> Path:
        first = filename_stem not in seen
        seen.append(filename_stem)
        if first:
            together.wait()
        if filename_stem == "img2_c1" and first:
            raise RuntimeError("dropped")
        if filename_stem == "img3_c1":
            raise RuntimeError("always down")
        out = Path(output_dir) / f"{filename_stem}.png"
        Image.new("RGB", (160, 90), (20, 30, 40)).save(out)
        return out

    result = image_pipeline.generate_candidates(deck, candidates=1, concurrency=3, image_gen_runner=runner)
    assert [i.image_id for i in result.items] == ["img1", "img2", "img3"]
    assert result.errors == ["img3 candidate #1: always down"]
    assert seen.count("img2_c1") == 2 and seen.count("img3_c1") == 2 and seen.count("img1_c1") == 1
    assert list(json.loads(result.manifest_path.read_text("utf-8"))["slots"]) == ["img1", "img2", "img3"]


def test_shared_direction_reaches_every_prompt(tmp_path: Path) -> None:
    deck = _deck(tmp_path, [_slide("01_cover", "cover-hero", images=[_image("photo", id="a"), _image(id="b")])])
    board = _board(deck)
    board["imagery"] = {"set_direction": "Shared set: smoked glass"}
    (deck / "storyboard.json").write_text(json.dumps(board), encoding="utf-8")
    prompts = [i.art_directed_prompt for i in image_pipeline.build_image_plan(deck)]
    assert len(prompts) == 2 and all("Shared set: smoked glass" in p for p in prompts)


def test_unreachable_gateway_explains_then_fallback_keeps_deck_going(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_BASE_URL", "http://127.0.0.1:9/v1")
    monkeypatch.delenv("IMAGE_BACKEND", raising=False)
    media = _slide("02_media", "split-media", images=[_image("photo", id="b")], visual={"carrier": "image", "job": "x"})
    deck = _deck(tmp_path, [_slide("01_cover", "cover-hero", images=[_image("photo", id="a")]), media])
    result = image_pipeline.generate_candidates(deck)
    assert not result.ok and "连不上" in result.errors[0] and "fallback" in result.errors[1]

    (deck / "images" / "a.jpg").write_bytes(b"x")
    out = asset_plan.drop_missing(deck, "网关停机")
    assert [d["image_id"] for d in out["dropped"]] == ["b"] and out["replan_visual"] == ["02_media"]
    board = _board(deck)
    assert validate.validate_data("storyboard", board).ok
    assert "none_reason" not in board["imagery"] and board["slides"][0]["images"]
    (deck / "images" / "a.jpg").unlink()
    asset_plan.drop_missing(deck, "网关停机")
    assert _board(deck)["imagery"]["none_reason"] == "网关停机"
    report = deck_lint.lint_deck(deck)
    assert not {f.code for f in report.findings if f.code.startswith("ASSET_")}
    assert "网关停机" in deck_lint.render_markdown_report(report, deck)


def test_backend_none_switches_generation_off(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("IMAGE_BACKEND", "none")
    deck = _deck(tmp_path, [_slide("01_cover", "cover-hero", images=[_image("photo")])])
    result = image_pipeline.generate_candidates(deck)
    assert not result.ok and "IMAGE_BACKEND=none" in result.errors[0]


def _asset_codes(deck: Path) -> list[str]:
    return [f.code for f in deck_lint.lint_deck(deck).findings if f.code.startswith("ASSET_")]


def test_lint_asset_rules(tmp_path: Path) -> None:
    assert _asset_codes(_deck(tmp_path / "a", _launch())) == ["ASSET_PLAN_MISSING"]
    assert _asset_codes(_deck(tmp_path / "b", _launch(), imagery=None)) == []
    assert _asset_codes(_deck(tmp_path / "c", _launch(), imagery="none")) == []

    slides = [_slide("01_cover", "cover-hero", images=[_image()])]
    deck = _deck(tmp_path / "d", slides)
    assert _asset_codes(deck) == ["ASSET_NOT_PLACED"]
    (deck / "images").mkdir()
    ring = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    ring.paste((60, 180, 220, 255), (30, 30, 70, 70))
    ring.save(deck / "images" / "ring.png")
    assert _asset_codes(deck) == ["ASSET_NOT_PLACED"]
    placed = '<g id="d" data-pptx-role="decoration"><image href="../images/ring.png" width="400" height="400"/></g>'
    (deck / "svg_output" / "01_cover.svg").write_text(SVG.format(placed), encoding="utf-8")
    assert _asset_codes(deck) == []
    assert _asset_codes(_deck(tmp_path / "e", slides, imagery="photo-only")).count("ASSET_AGAINST_CHOICE") == 1


def test_authoring_brief_shows_purpose(tmp_path: Path) -> None:
    deck = _deck(tmp_path, [_slide("01_cover", "cover-hero", images=[_image(purpose="承接开场")])])
    engine.authoring_brief(deck)
    assert "承接开场" in (deck / "authoring-prompt.md").read_text("utf-8")
