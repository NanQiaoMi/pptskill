"""Windows branches, exercised on any system by pretending to be on Windows."""

from __future__ import annotations

import io
import json
import sys
from hashlib import sha256
from pathlib import Path

import engine
import host
import pytest
import snapshot

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import fetch_fonts  # noqa: E402

CHROME = "Google/Chrome/Application/chrome.exe"
EDGE = "Microsoft/Edge/Application/msedge.exe"


@pytest.fixture
def windows(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, Path]:
    """A Windows machine with empty install folders and nothing on PATH."""
    roots = {name: tmp_path / name for name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")}
    for name, root in roots.items():
        root.mkdir()
        monkeypatch.setenv(name, str(root))
    monkeypatch.delenv("CHROME_BIN", raising=False)
    monkeypatch.setattr(host, "is_windows", lambda: True)
    monkeypatch.setattr("shutil.which", lambda *_args, **_kwargs: None)
    # Hide this machine's own browser and office suite from the fixed-path checks.
    real = Path.is_file
    monkeypatch.setattr(Path, "is_file", lambda self: self.is_relative_to(tmp_path) and real(self))
    return roots


def _install(root: Path, relative: str) -> str:
    program = root / relative
    program.parent.mkdir(parents=True)
    program.touch()
    return str(program)


def test_chrome_is_found_and_preferred_over_edge(windows: dict[str, Path]):
    assert engine.find_chrome() is None
    edge = _install(windows["PROGRAMFILES(X86)"], EDGE)
    assert engine.find_chrome() == edge
    chrome = _install(windows["LOCALAPPDATA"], CHROME)
    assert engine.find_chrome() == chrome


def test_libreoffice_uses_the_waiting_launcher(windows: dict[str, Path]):
    assert snapshot._find_soffice() is None
    gui = _install(windows["PROGRAMFILES"], "LibreOffice/program/soffice.exe")
    assert snapshot._find_soffice() == gui
    console = Path(gui).with_suffix(".com")
    console.touch()
    assert snapshot._find_soffice() == str(console)


def test_output_is_utf8_on_windows(monkeypatch: pytest.MonkeyPatch):
    raw = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(raw, encoding="cp1252"))
    monkeypatch.setattr(sys, "stderr", io.StringIO())  # not every replacement stream can be reconfigured
    monkeypatch.setattr(host, "is_windows", lambda: True)
    host.use_utf8_stdio()
    print("✓ 完成", flush=True)
    assert raw.getvalue().decode("utf-8").strip() == "✓ 完成"


def test_files_and_folders_are_copied_when_links_are_refused(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    source = tmp_path / "sources"
    source.mkdir()
    (source / "原文.md").write_text("内容", encoding="utf-8")

    def refuse(*_args, **_kwargs):
        raise OSError("a required privilege is not held by the client")

    monkeypatch.setattr(Path, "symlink_to", refuse)
    monkeypatch.setattr(host, "is_windows", lambda: False)
    with pytest.raises(OSError):
        host.link_or_copy(source, tmp_path / "posix")
    monkeypatch.setattr(host, "is_windows", lambda: True)
    host.link_or_copy(source, tmp_path / "copy")
    assert (tmp_path / "copy" / "原文.md").read_text(encoding="utf-8") == "内容"
    host.link_or_copy(source / "原文.md", tmp_path / "one.md")
    assert (tmp_path / "one.md").read_text(encoding="utf-8") == "内容"


def test_other_systems_get_no_windows_paths(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(host, "is_windows", lambda: False)
    monkeypatch.setenv("PROGRAMFILES", str(tmp_path))
    _install(tmp_path, CHROME)
    assert host.installed_program(CHROME) is None
    assert host.windows_fonts("arial.ttf") == ()


def test_fetch_fonts_leaves_nothing_behind_on_a_bad_download(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(fetch_fonts, "download", lambda _url, dest: dest.write_bytes(b"error page"))
    item = {"file": "A.ttf", "url": "https://invalid.local/a", "sha256": sha256(b"font").hexdigest()}
    lock = tmp_path / "lock.json"
    lock.write_text(json.dumps({"fonts": [item]}), encoding="utf-8")
    assert fetch_fonts.main(["--dir", str(tmp_path / "f"), "--lock", str(lock)]) == 1
    assert [p.name for p in (tmp_path / "f").iterdir()] == ["OFL.txt"]


def test_every_script_goes_through_host():
    """New scripts are written on a Mac, where forgetting these two fails nowhere else."""
    folder = Path(host.__file__).parent
    sources = {p.name: p.read_text(encoding="utf-8") for p in folder.glob("*.py") if p.name != "host.py"}
    links = [name for name, text in sources.items() if ".symlink_to(" in text or "os.symlink(" in text]
    assert not links, f"use host.link_or_copy: {links}"
    entry = 'if __name__ == "__main__":'
    silent = [name for name, text in sources.items() if entry in text and "use_utf8_stdio()" not in text.split(entry)[1]]
    assert not silent, f"call host.use_utf8_stdio() first: {silent}"
