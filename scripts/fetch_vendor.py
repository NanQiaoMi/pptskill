#!/usr/bin/env python3
"""Fetch and verify the pinned read-only ppt-master v6.11.0 distribution.

Usage:
    python3 scripts/fetch_vendor.py          # fetch if missing, then verify
    python3 scripts/fetch_vendor.py --check  # verify existing vendor/ppt-master only
    python3 scripts/fetch_vendor.py --force  # re-download and replace vendor/ppt-master
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
UPSTREAM_REPO = "hugohe3/ppt-master"
UPSTREAM_TAG = "v6.11.0"
UPSTREAM_COMMIT = "f2f03da8f81bea8eec6ab680809fcf106cb20041"
TARBALL_URL = f"https://github.com/{UPSTREAM_REPO}/archive/{UPSTREAM_COMMIT}.tar.gz"
TARGET_DIR = REPO_ROOT / "vendor" / "ppt-master"
REQUIRED_SUBPATH = ("skills", "ppt-master")


def _attribution_guard_path(vendor_dir: Path = TARGET_DIR) -> Path:
    return vendor_dir / "scripts" / "attribution_guard.py"


def check_vendor(vendor_dir: Path = TARGET_DIR) -> bool:
    """Return True if vendor/ppt-master exists and passes attribution_guard.py."""
    skill_md = vendor_dir / "SKILL.md"
    guard = _attribution_guard_path(vendor_dir)
    if not vendor_dir.is_dir() or not skill_md.is_file() or not guard.is_file():
        return False
    completed = subprocess.run(
        [sys.executable, str(guard)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return completed.returncode == 0


def _safe_extract_skill(tar_path: Path, staging_dir: Path) -> Path:
    """Extract only <root>/skills/ppt-master/ from the upstream archive."""
    subpath_prefix = "/".join(REQUIRED_SUBPATH) + "/"
    extracted_root: Path | None = None
    with tarfile.open(tar_path, mode="r:gz") as archive:
        for member in archive.getmembers():
            parts = Path(member.name).parts
            if len(parts) < 4:
                continue
            if parts[1:3] != REQUIRED_SUBPATH:
                continue
            rel_parts = parts[3:]
            if any(part in ("..", "") for part in rel_parts):
                raise ValueError(f"Unsafe archive member path: {member.name}")
            if member.issym() or member.islnk():
                raise ValueError(f"Links not allowed in vendor archive: {member.name}")
            target_path = staging_dir.joinpath(*rel_parts)
            if not str(target_path.resolve()).startswith(str(staging_dir.resolve())):
                raise ValueError(f"Archive path escapes staging dir: {member.name}")
            if member.isdir():
                target_path.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                target_path.parent.mkdir(parents=True, exist_ok=True)
                src_file = archive.extractfile(member)
                if src_file is None:
                    raise RuntimeError(f"Failed to read archive member: {member.name}")
                with src_file, target_path.open("wb") as dst_file:
                    shutil.copyfileobj(src_file, dst_file)
                target_path.chmod(member.mode & 0o777)
            extracted_root = staging_dir
    if extracted_root is None or not (staging_dir / "SKILL.md").is_file():
        raise RuntimeError(
            f"Archive did not contain expected {subpath_prefix} directory"
        )
    return staging_dir


def fetch_vendor(
    *,
    vendor_dir: Path = TARGET_DIR,
    force: bool = False,
    tarball_url: str = TARBALL_URL,
) -> Path:
    """Ensure pinned vendor/ppt-master is present and verified."""
    if not force and check_vendor(vendor_dir):
        return vendor_dir

    vendor_parent = vendor_dir.parent
    vendor_parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(
        prefix=".fetch-vendor-", dir=vendor_parent
    ) as tmp_dir_raw:
        tmp_dir = Path(tmp_dir_raw)
        tar_path = tmp_dir / f"ppt-master-{UPSTREAM_TAG}.tar.gz"
        staging_dir = tmp_dir / "ppt-master"
        staging_dir.mkdir(parents=True, exist_ok=True)

        request = urllib.request.Request(
            tarball_url,
            headers={"User-Agent": "deck-designer-fetch-vendor/1.0"},
        )
        with urllib.request.urlopen(request, timeout=180) as response:
            with tar_path.open("wb") as out_file:
                shutil.copyfileobj(response, out_file)

        _safe_extract_skill(tar_path, staging_dir)
        if not check_vendor(staging_dir):
            raise RuntimeError(
                "Extracted vendor/ppt-master failed attribution_guard.py verification"
            )

        backup_dir: Path | None = None
        if vendor_dir.exists():
            backup_dir = tmp_dir / "backup-old"
            vendor_dir.rename(backup_dir)
        try:
            staging_dir.rename(vendor_dir)
        except Exception:
            if backup_dir is not None and backup_dir.exists() and not vendor_dir.exists():
                backup_dir.rename(vendor_dir)
            raise

    if not check_vendor(vendor_dir):
        raise RuntimeError(
            f"Final verification failed for {vendor_dir}"
        )
    return vendor_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fetch and verify pinned ppt-master v6.11.0 into vendor/ppt-master."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify existing vendor/ppt-master without downloading.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download and atomically replace vendor/ppt-master.",
    )
    args = parser.parse_args(argv)

    if args.check:
        if check_vendor(TARGET_DIR):
            print(
                f"OK: {TARGET_DIR} ({UPSTREAM_REPO}@{UPSTREAM_TAG} / {UPSTREAM_COMMIT[:12]})"
            )
            return 0
        print(
            f"MISSING OR INVALID: {TARGET_DIR}. Run: python3 scripts/fetch_vendor.py",
            file=sys.stderr,
        )
        return 1

    try:
        path = fetch_vendor(vendor_dir=TARGET_DIR, force=args.force)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(
        f"READY: {path} ({UPSTREAM_REPO}@{UPSTREAM_TAG} / {UPSTREAM_COMMIT[:12]})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
