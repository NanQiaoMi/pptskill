"""M14 PR W: a cold start sees only the material, and the judge does not know whose pages these are."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

import snapshot

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals"))

import cold_start  # noqa: E402
import run_eval  # noqa: E402

PAGE = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720"><rect width="1280" height="720" fill="{}"/></svg>'


# ---------------------------------------------------------------- kit


def test_kit_holds_the_request_and_the_skill_and_nothing_from_before(tmp_path: Path) -> None:
    kit = cold_start.build_kit("training", tmp_path / "kit", tools=())
    assert {p.name for p in kit.iterdir()} == {"TASK.md", "input.md", "skill", "work", "fonts.lock.json"}
    assert not list((kit / "work").iterdir()) and not list(kit.rglob("__pycache__"))
    assert (kit / "skill/deck-designer/SKILL.md").is_file()
    case = run_eval.load_case("training")
    task = (kit / "TASK.md").read_text("utf-8")
    assert all(item in task for item in case["brief"]["must_keep"]) and "first_round/svg_output" in task


def test_kit_can_stop_at_the_storyboard(tmp_path: Path) -> None:
    task = (cold_start.build_kit("launch", tmp_path / "kit", tools=(), until="storyboard") / "TASK.md").read_text("utf-8")
    assert "只做到分镜" in task and "first_round" not in task and ".pptx`。" not in task


def test_kit_forgets_commands_that_point_back_to_the_repository(tmp_path: Path) -> None:
    (tmp_path / "pip").write_text(f"#!{ROOT}/.venv/bin/python\n", encoding="utf-8")
    (tmp_path / "other").write_text("#!/bin/sh\n", encoding="utf-8")
    kept = {"other"}
    try:
        (tmp_path / "python").symlink_to(sys.executable)
        kept.add("python")
    except OSError:  # Windows refuses symlinks without Developer Mode or administrator rights
        if sys.platform != "win32":
            raise
    cold_start._forget_repository(tmp_path)
    assert {p.name for p in tmp_path.iterdir()} == kept


def test_skill_does_not_carry_the_answers_to_the_evaluation() -> None:
    names = ["ops-review", "meeting-notes", "run_eval", "evals/"]
    skill = ROOT / "skill/deck-designer"
    for path in [*skill.rglob("*.md"), *skill.rglob("*.py"), *skill.rglob("*.json")]:
        text = path.read_text("utf-8")
        assert not [n for n in names if n in text], path


def test_kit_refuses_the_repository_and_a_folder_in_use(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="outside the repository"):
        cold_start.build_kit("training", ROOT / "work" / "kit-test", tools=())
    (tmp_path / "mine.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(SystemExit, match="not empty"):
        cold_start.build_kit("training", tmp_path, tools=())


# ---------------------------------------------------------------- packet


def _deck(root: Path, colors: list[str], *, first: list[str] | None = None) -> Path:
    for folder, fills in (("svg_output", colors), ("first_round/svg_output", first or [])):
        for n, fill in enumerate(fills, 1):
            page = root / folder / f"{n:02d}_secret_name.svg"
            page.parent.mkdir(parents=True, exist_ok=True)
            page.write_text(PAGE.format(fill), encoding="utf-8")
    return root


@pytest.fixture
def drawn(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stand in for Chrome: the page is its background colour."""

    def render(deck: Path, *, contact_sheet: bool) -> snapshot.SnapshotResult:
        result = snapshot.SnapshotResult(ok=True)
        for svg in sorted((deck / "svg_output").glob("*.svg")):
            png = deck / f"{svg.stem}.png"
            Image.new("RGB", (64, 36), svg.read_text("utf-8").split('fill="')[1][:7]).save(png)
            result.images.append(png)
        return result

    monkeypatch.setattr(snapshot, "render_snapshots", render)


def _packet(tmp_path: Path) -> Path:
    old, best = tmp_path / "old", tmp_path / "best"
    _deck(old / "essay", ["#111111", "#222222"])
    _deck(best / "essay", ["#333333"])
    _deck(best / "training", ["#444444"])
    cold = _deck(tmp_path / "cold", ["#FFFFFF"], first=["#ABCDEF"])
    out = tmp_path / "out"
    cold_start.main(["packet", f"PR-F={old}", f"检查点={best}", f"冷启动:essay={cold}", "--out", str(out), "--seed", "3"])
    return out


def test_packet_takes_a_first_round_that_was_made_read_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    kept = _deck(tmp_path / "cold", ["#FFFFFF"], first=["#ABCDEF"]) / "first_round/svg_output"
    modes: list[int] = []
    monkeypatch.setattr(
        snapshot, "render_snapshots",
        lambda deck, **_: modes.append((deck / "svg_output").stat().st_mode & 0o200) or snapshot.SnapshotResult(ok=False),
    )
    kept.chmod(0o555)
    try:
        with pytest.raises(SystemExit):
            cold_start._render(tmp_path / "cold", tmp_path / "out")
    finally:
        kept.chmod(0o755)
    assert modes == [0o200]


def test_packet_tells_the_judge_nothing_about_where_a_deck_is_from(tmp_path: Path, drawn: None) -> None:
    out = _packet(tmp_path)
    key = json.loads((out / "key.json").read_text("utf-8"))
    assert sorted((v["label"], v["case"]) for v in key.values()) == [("PR-F", "essay"), ("冷启动", "essay"), ("检查点", "essay"), ("检查点", "training")]
    seen = " ".join(str(p.relative_to(out / "judge")) for p in (out / "judge").rglob("*"))
    seen += (out / "judge/scores.json").read_text("utf-8") + (out / "judge/README.md").read_text("utf-8")
    assert not [w for w in ("secret_name", "PR-F", "冷启动", "检查点", "essay", "training", "key.json") if w in seen]
    cold = next(n for n, v in key.items() if v["label"] == "冷启动")
    with Image.open(out / "judge/decks" / cold / "01.png") as page:
        assert page.getpixel((5, 5)) == (0xAB, 0xCD, 0xEF), "the first round is judged, not the pages after rework"


@pytest.mark.parametrize(("pair", "problem"), [("essay", "LABEL=DIR"), ("x:nope=.", "unknown case"), ("x=.", "no deck with pages")])
def test_packet_says_what_is_wrong_with_a_source(tmp_path: Path, pair: str, problem: str) -> None:
    with pytest.raises(SystemExit, match=problem):
        cold_start._sources([pair.replace("=.", f"={tmp_path}")])


# ---------------------------------------------------------------- tally


def _fill(out: Path, marks: dict[str, int]) -> None:
    key = json.loads((out / "key.json").read_text("utf-8"))
    path = out / "judge/scores.json"
    data = json.loads(path.read_text("utf-8"))
    for name, deck in data.items():
        deck["verdict"] = "可以用"
        for page in deck["pages"].values():
            page.update(scores=dict.fromkeys(page["scores"], marks[key[name]["label"]]), best="标题", worst="页脚")
    path.write_text(json.dumps(data), encoding="utf-8")


@pytest.mark.parametrize(("cold", "code"), [(5, 0), (4, 1)])
def test_tally_puts_labels_back_and_checks_the_limits(tmp_path: Path, drawn: None, cold: int, code: int) -> None:
    out = _packet(tmp_path)
    _fill(out, {"PR-F": 4, "检查点": 5, "冷启动": cold})
    assert cold_start.main(["tally", str(out)]) == code
    report = (out / "report.md").read_text("utf-8")
    assert "| 维度 | PR-F | 检查点 | 冷启动 |" in report and f"**{cold}.00**" in report
    assert ("**否**" in report) is bool(code)


def test_tally_does_not_count_a_half_filled_sheet(tmp_path: Path, drawn: None) -> None:
    out = _packet(tmp_path)
    with pytest.raises(SystemExit, match="whole number from 1 to 5"):
        cold_start.main(["tally", str(out)])
    _fill(out, {"PR-F": 4, "检查点": 5, "冷启动": 5})
    path = out / "judge/scores.json"
    data = json.loads(path.read_text("utf-8"))
    next(iter(data.values()))["pages"].popitem()
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(SystemExit, match="do not match the pictures"):
        cold_start.main(["tally", str(out)])


# ---------------------------------------------------------------- pictures on a busy computer


@pytest.mark.parametrize(("dies", "drawn_at_all"), [(1, True), (9, False)])
def test_snapshot_tries_again_when_chrome_dies(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, dies: int, drawn_at_all: bool) -> None:
    deck = _deck(tmp_path / "deck", ["#FFFFFF"])
    calls: list[int] = []

    def run(command, **_):
        calls.append(1)
        if len(calls) > dies:
            Image.new("RGB", (1280, 720)).save(deck / "snapshots/01_secret_name.png")
        return subprocess.CompletedProcess(command, 0 if len(calls) > dies else 2, "", "library load denied")

    monkeypatch.setattr(snapshot, "_find_chrome", lambda: "chrome")
    monkeypatch.setattr(snapshot.subprocess, "run", run)
    monkeypatch.setattr(snapshot.time, "sleep", lambda _: None)
    result = snapshot.render_snapshots(deck, local_fonts=False)
    assert result.ok is drawn_at_all and len(calls) == (2 if drawn_at_all else snapshot.RENDER_ATTEMPTS)
    assert any("2 tries" in w for w in result.warnings) is drawn_at_all
    assert bool(result.errors) is not drawn_at_all


def test_packet_refuses_a_deck_whose_pictures_are_missing(tmp_path: Path) -> None:
    deck = _deck(tmp_path / "deck", ["red"])
    page = next((deck / "svg_output").glob("*.svg"))
    page.write_text(page.read_text("utf-8").replace("</svg>", '<image href="../images/a.png"/></svg>'), encoding="utf-8")
    assert cold_start.missing_images(deck) == ["../images/a.png"]
    with pytest.raises(SystemExit, match="pictures are missing"):
        cold_start._render(deck, tmp_path / "out")
    (deck / "images").mkdir()
    (deck / "images/a.png").write_bytes(b"x")
    assert cold_start.missing_images(deck) == []
