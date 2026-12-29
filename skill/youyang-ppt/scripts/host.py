"""What differs between Windows and macOS / Linux, kept in one place."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path


def is_windows() -> bool:
    return sys.platform == "win32"


def use_utf8_stdio() -> None:
    """Print UTF-8 on Windows, where a piped stdout otherwise uses the ANSI code page.

    Without this, Chinese text reaches the calling agent garbled, and a character
    the code page lacks (``✓``) stops the command with UnicodeEncodeError.
    """

    if not is_windows():
        return
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


def installed_program(*relative: str) -> str | None:
    """First of these paths that exists under a Windows install root, in the given order."""

    if not is_windows():
        return None
    roots = [
        Path(value)
        for name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")
        if (value := os.environ.get(name))
    ]
    for item in relative:
        for root in roots:
            candidate = root / item
            if candidate.is_file():
                return str(candidate)
    return None


def windows_fonts(*names: str) -> tuple[str, ...]:
    """Paths of fonts in the Windows font folder; empty on other systems."""

    if not is_windows():
        return ()
    folder = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "Fonts"
    return tuple(str(folder / name) for name in names)


def link_or_copy(source: Path, target: Path) -> None:
    """Link a file or folder, or copy it on Windows, where links need a special privilege."""

    try:
        target.symlink_to(source, target_is_directory=source.is_dir())
    except OSError:
        if not is_windows():
            raise
        if source.is_dir():
            shutil.copytree(source, target)
        else:
            shutil.copy2(source, target)
