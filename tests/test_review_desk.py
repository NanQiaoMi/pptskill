"""M14 PR O: one local page to look through a deck."""

from __future__ import annotations

import ast
import base64
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import engine
import pytest
import review_desk
import snapshot
from PIL import Image

SCRIPTS = Path(review_desk.__file__).parent
EVIL = '</script><img src=x onerror="document.title=1"><b>标题</b>'


def _shot(path: Path, color: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (1280, 720), color).save(path)


def _deck(tmp_path: Path) -> Path:
    deck = tmp_path / "deck"
    (deck / "svg_output").mkdir(parents=True)
    slides = [{"id": "01_a", "message": "一", "copy": {"headline": EVIL}, "notes": "讲稿"}, {"id": "02_b", "message": "二"}, {"id": "03_c", "message": "三"}]
    (deck / "storyboard.json").write_text(json.dumps({"slides": slides}), "utf-8")
    for name, color in (("01_a", "red"), ("02_b", "blue")):
        page = deck / f"svg_output/{name}.svg"
        page.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720"/>', "utf-8")
        os.utime(page, (1000, 1000))
        _shot(deck / f"snapshots/{name}.png", color)
    return deck


def _data(index: Path) -> dict:
    return json.loads(re.search(r'id="data">(.*?)</script>', index.read_text("utf-8"), re.S)[1])


def test_pages_come_in_order_and_undrawn_ones_say_so(tmp_path: Path) -> None:
    data = _data(review_desk.build(_deck(tmp_path)))
    assert [(s["id"], bool(s["now"])) for s in data["slides"]] == [("01_a", True), ("02_b", True), ("03_c", False)]
    assert data["slides"][0]["title"] == EVIL and data["slides"][0]["speech"] == "讲稿"
    assert data["motion"] is None and data["styles"] is None and not data["checked"]


def test_findings_scores_and_stale_results(tmp_path: Path) -> None:
    deck = _deck(tmp_path)
    (deck / "validation").mkdir()
    lint = {"findings": [{"code": "MIN_FONT_SIZE", "severity": "error", "slide_id": "01_a", "message": "14px"}, {"code": "NEW_RULE", "severity": "warning", "slide_id": None, "message": "m"}]}
    (deck / "validation/deck_lint.json").write_text(json.dumps(lint), "utf-8")
    (deck / "validation/svg_quality_report.json").write_text(json.dumps({"categories": {"blocking": {"issues": [{"file": "02_b.svg", "message": "bad"}]}}}), "utf-8")
    rounds = [{"slides": {}}, {"round": 2, "summary": {"deck_avg": 4.4}, "slides": {"01_a": {"page_avg": 4.5, "scores": {"focal_hierarchy": {"score": 5, "observation": "清楚"}}}}}]
    (deck / "validation/visual_review.json").write_text(json.dumps({"rounds": rounds}), "utf-8")
    data = _data(review_desk.build(deck))
    one, two, _ = data["slides"]
    assert one["findings"] == [{"severity": "error", "title": "字太小", "detail": "14px"}]
    assert two["findings"][0]["title"] == "导出检查没通过"
    assert data["findings"][0]["title"] == "NEW_RULE"
    assert one["score"] == {"average": 4.5, "items": [{"name": "主次", "score": 5, "why": "清楚"}]}
    assert data["notices"] == []
    os.utime(deck / "validation/deck_lint.json", (500, 500))
    assert any("重新检查" in n for n in _data(review_desk.build(deck))["notices"])


def test_broken_files_do_not_stop_the_page(tmp_path: Path) -> None:
    deck = _deck(tmp_path)
    (deck / "validation").mkdir()
    for name, text in (("deck_lint", '{"findings": 3}'), ("visual_review", '{"rounds": [{"slides": [], "summary": 1}]}'), ("svg_quality_report", '{"categories": []}')):
        (deck / f"validation/{name}.json").write_text(text, "utf-8")
    assert len(_data(review_desk.build(deck))["slides"]) == 3


def test_every_design_rule_has_a_plain_name() -> None:
    codes = {
        node.value for name in ("deck_lint.py", "brand_apply.py") for node in ast.walk(ast.parse((SCRIPTS / name).read_text("utf-8")))
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and re.fullmatch(r"[A-Z]+(?:_[A-Z0-9]+)+", node.value)
    }
    assert len(codes) > 40 and codes <= set(review_desk.LABELS)


def test_the_previous_version_is_kept_and_older_ones_are_not(tmp_path: Path) -> None:
    deck = _deck(tmp_path)
    first = _data(review_desk.build(deck))["slides"][0]
    assert first["before"] is None
    _shot(deck / "snapshots/01_a.png", "green")
    second = _data(review_desk.build(deck))["slides"][0]
    assert second["before"] == first["now"] != second["now"]
    assert _data(review_desk.build(deck))["slides"][0] == second  # nothing changed, so still comparable
    (deck / "review/shots/mine.png").write_bytes(b"x")
    _shot(deck / "snapshots/01_a.png", "white")
    third = _data(review_desk.build(deck))["slides"][0]
    names = {p.name for p in (deck / "review/shots").iterdir()}
    assert third["before"] == second["now"] and f"{first['now']}.png" not in names and "mine.png" in names


def test_only_outdated_pictures_are_rendered_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    deck, asked = _deck(tmp_path), []

    def fake(folder, *, slides):
        asked.append(slides)
        return snapshot.SnapshotResult(ok=False, errors=["没有 Chrome"])

    monkeypatch.setattr(snapshot, "render_snapshots", fake)
    review_desk.build(deck)
    assert asked == []
    os.utime(deck / "snapshots/02_b.png", (500, 500))
    assert "没有 Chrome" in _data(review_desk.build(deck))["notices"][0]
    assert asked == [["02_b"]]


def test_drafts_are_offered_and_paths_cannot_leave_the_folder(tmp_path: Path) -> None:
    deck = _deck(tmp_path)
    _shot(deck / "variants/01_a/split.png", "yellow")
    _shot(tmp_path / "secret.png", "black")
    drafts = [{"letter": "A", "name": "左题右图", "why": "w", "file": "01_a/split.svg"}, {"letter": "B", "name": "x", "file": "../../secret.svg"}, {"letter": "C", "name": "没画", "file": "01_a/none.svg"}]
    (deck / "variants/plan.json").write_text(json.dumps({"pages": [{"slide_id": "01_a", "drafts": drafts}]}), "utf-8")
    assert [d["letter"] for d in _data(review_desk.build(deck))["slides"][0]["drafts"]] == ["A"]


def test_style_samples_alone_are_enough(tmp_path: Path) -> None:
    deck = tmp_path / "deck"
    (deck / "style_samples").mkdir(parents=True)
    with pytest.raises(review_desk.ReviewDeskError, match="style_samples.py"):
        review_desk.build(deck)
    (deck / "style_samples/index.html").write_text("x", "utf-8")
    (deck / "style_samples/candidates.json").write_text(json.dumps({"selected": None, "candidates": [{"slug": "a", "name": "甲", "brand_notes": ["太像"]}]}), "utf-8")
    data = _data(review_desk.build(deck))
    assert data["slides"] == [] and data["styles"]["candidates"][0]["notes"] == ["太像"]


def test_the_page_cannot_reach_the_network_or_run_words_from_the_deck(tmp_path: Path) -> None:
    page = review_desk.build(_deck(tmp_path)).read_text("utf-8")
    assert page.count("</script>") == 2 and "http://" not in page and "https://" not in page
    script = re.findall(r"<script>(.*?)</script>", page, re.S)[0]
    assert f"'sha256-{base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()}'" in page
    assert "default-src 'none'" in page and "connect-src" not in page
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(", script)


def test_it_runs_in_a_browser(tmp_path: Path) -> None:
    chrome = engine.find_chrome()
    if not chrome:
        pytest.skip("no Chrome")
    index = review_desk.build(_deck(tmp_path))
    done = subprocess.run(
        [chrome, "--headless=new", "--disable-gpu", "--no-sandbox", f"--user-data-dir={tmp_path / 'profile'}", "--virtual-time-budget=2000", "--dump-dom", index.as_uri()],
        capture_output=True, text=True, timeout=60)
    body = done.stdout.split('id="data"')[0]
    assert "看稿 · deck" in body and "1 / 3" in body and body.count('aria-label="第 ') == 3
    assert "&lt;img src=x" in body and "<img src=\"x\"" not in body


def test_command(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert engine.main(["review", str(_deck(tmp_path))]) == 0
    assert str(Path("review/index.html")) in capsys.readouterr().out
    assert engine.main(["review", str(tmp_path / "none")]) == 1
