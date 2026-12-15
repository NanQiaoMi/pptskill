"""Tests for pinned vendor/ppt-master fetch & verification script."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FETCH_SCRIPT = REPO_ROOT / "scripts" / "fetch_vendor.py"


def _load_fetch_vendor():
    spec = importlib.util.spec_from_file_location("fetch_vendor", FETCH_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_pinned_upstream_constants() -> None:
    mod = _load_fetch_vendor()
    assert mod.UPSTREAM_REPO == "hugohe3/ppt-master"
    assert mod.UPSTREAM_TAG == "v6.11.0"
    assert mod.UPSTREAM_COMMIT == "f2f03da8f81bea8eec6ab680809fcf106cb20041"
    assert mod.UPSTREAM_COMMIT in mod.TARBALL_URL
    assert mod.TARGET_DIR == REPO_ROOT / "vendor" / "ppt-master"


def test_fetch_vendor_check_passes_on_workspace() -> None:
    completed = subprocess.run(
        [sys.executable, str(FETCH_SCRIPT), "--check"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=REPO_ROOT,
    )
    assert completed.returncode == 0, completed.stderr or completed.stdout
    assert "v6.11.0" in completed.stdout


def test_fetch_vendor_check_fails_on_missing_dir(tmp_path: Path) -> None:
    mod = _load_fetch_vendor()
    assert mod.check_vendor(tmp_path / "missing-vendor") is False
