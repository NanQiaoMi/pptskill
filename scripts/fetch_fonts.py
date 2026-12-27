#!/usr/bin/env python3
"""Fetch and verify the pinned OFL-1.1 static TrueType fonts in fonts.lock.json.

Usage:
    python3 scripts/fetch_fonts.py [--check] [--dir <fonts_dir>] [--lock <lock_file>]

Works on macOS, Linux and Windows with the standard library only. Idempotent and
offline-safe:
- Files whose SHA-256 matches the lock are skipped without network access.
- --check verifies the fonts and OFL.txt locally and never downloads.
- A failed download leaves no partial font behind.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

OFL_TEXT = """\
Bundled Font Copyright Notices (SIL Open Font License 1.1)
==========================================================

- Inter: Copyright 2016 The Inter Project Authors (https://github.com/rsms/inter)
- Source Serif 4: Copyright 2014-2023 Adobe (http://www.adobe.com/), with Reserved Font Name 'Source'.
- Noto Sans SC: Copyright 2014-2021 Adobe (http://www.adobe.com/), with Reserved Font Name 'Source'.
- Noto Serif SC: Copyright 2017-2024 Adobe (http://www.adobe.com/).
- LXGW WenKai Lite: Copyright 2021-2026 LXGW (https://github.com/lxgw/LxgwWenKai-Lite), with Reserved Font Name '霞鹜', '霞鶩', '落霞孤鹜', '落霞孤鶩' and 'LXGW'.
  Copyright 2020 The Klee Project Authors (https://github.com/fontworks-fonts/Klee)
- Smiley Sans: Copyright 2022-2024 atelierAnchor (https://atelier-anchor.com), with Reserved Font Name 'Smiley' and '得意黑'.

------------------------------------------------------------------------------
SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007
------------------------------------------------------------------------------

PREAMBLE
The goals of the Open Font License (OFL) are to stimulate worldwide
development of collaborative font projects, to support the font creation
efforts of academic and linguistic communities, and to provide a free and
open framework in which fonts may be shared and improved in partnership
with others.

The OFL allows the licensed fonts to be used, studied, modified and
redistributed freely as long as they are not sold by themselves. The
fonts, including any derivative works, can be bundled, embedded,
redistributed and/or sold with any software provided that any reserved
names are not used by derivative works. The fonts and derivatives,
however, cannot be released under any other type of license. The
requirement for fonts to remain under this license does not apply
to any document created using the fonts or their derivatives.

DEFINITIONS
"Font Software" refers to the set of files released by the Copyright
Holder(s) under this license and clearly marked as such. This may
include source files, build scripts and documentation.

"Reserved Font Name" refers to any names specified as such after the
copyright statement(s).

"Original Version" refers to the collection of Font Software components as
distributed by the Copyright Holder(s).

"Modified Version" refers to any derivative made by adding to, deleting,
or substituting -- in part or in whole -- any of the components of the
Original Version, by changing formats or by porting the Font Software to a
new environment.

"Author" refers to any designer, engineer, contributor, technical
writer or other person who created or contributed to the Font Software.

PERMISSION & CONDITIONS
Permission is hereby granted, free of charge, to any person obtaining
a copy of the Font Software, to use, study, copy, merge, embed, modify,
redistribute, and sell modified and unmodified copies of the Font
Software, subject to the following conditions:

1) Neither the Font Software nor any of its individual components,
in Original or Modified Versions, may be sold by itself.

2) Original or Modified Versions of the Font Software may be bundled,
redistributed and/or sold with any software, provided that each copy
contains the above copyright notice and this license. These can be
included either as stand-alone text files, human-readable headers or
in the appropriate machine-readable metadata fields within text or
binary files as long as those fields can be easily viewed by the user.

3) No Modified Version of the Font Software may use the Reserved Font
Name(s) unless explicit written permission is granted by the Copyright
Holder. This restriction only applies to the primary font name as
specified to the users.

4) The name(s) of the Copyright Holder(s) or the Author(s) of the Font
Software shall not be used to endorse or promote products derived from
the Font Software without specific prior written permission.

5) The Font Software, modified or unmodified, in part or in whole,
must be distributed using this license, and may not be distributed under
any other license. The requirement for fonts to remain under this
license does not apply to any document created using the Font Software.

TERMINATION
This license becomes null and void if any of the above conditions are
not met.

DISCLAIMER
THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO ANY WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT
OF COPYRIGHT, PATENT, TRADE MARK, OR OTHER RIGHT. IN NO EVENT SHALL THE
COPYRIGHT HOLDER BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY,
INCLUDING ANY ACTION IN CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT
OF OR IN CONNECTION WITH THE FONT SOFTWARE OR THE USE OR OTHER DEALINGS
IN THE FONT SOFTWARE.
"""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url: str, dest: Path) -> None:
    curl = shutil.which("curl")
    if curl:
        subprocess.run(
            [curl, "-fsSL", "--retry", "2", "--retry-delay", "1", "--connect-timeout", "10",
             "--max-time", "120", "-o", str(dest), url],
            check=True,
        )
        return
    request = urllib.request.Request(url, headers={"User-Agent": "deck-designer-fetch-fonts/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response, dest.open("wb") as out:
        shutil.copyfileobj(response, out)


def fetch_font(item: dict, target: Path) -> None:
    """Download one font, verify it, and only then put it in place."""

    partial = target.with_name(f"{target.name}.tmp.{os.getpid()}")
    try:
        download(item["url"], partial)
        member = item.get("archive_member")
        if member:
            # Published only as an archive: check the archive, then take the one pinned file out of it.
            if sha256_file(partial) != item.get("archive_sha256"):
                raise ValueError(f"archive for {item['file']} failed sha256 verification")
            with zipfile.ZipFile(partial) as archive:
                if member not in archive.namelist():
                    raise ValueError(f"archive for {item['file']} lacks {member}")
                data = archive.read(member)
            partial.write_bytes(data)
        actual = sha256_file(partial)
        if actual != item["sha256"]:
            raise ValueError(f"sha256 mismatch (expected {item['sha256']}, got {actual})")
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download and verify pinned OFL-1.1 fonts into .fonts/.")
    parser.add_argument("--check", action="store_true", help="verify existing files without downloading")
    parser.add_argument("--dir", type=Path, default=REPO_ROOT / ".fonts", help="target font directory")
    parser.add_argument("--lock", type=Path, default=REPO_ROOT / "fonts.lock.json", help="path to fonts.lock.json")
    args = parser.parse_args(argv)

    if not args.lock.is_file():
        print(f"Error: lock file not found: {args.lock}", file=sys.stderr)
        return 1
    fonts = json.loads(args.lock.read_text(encoding="utf-8")).get("fonts", [])
    if not fonts:
        print(f"Error: no font entries found in {args.lock}", file=sys.stderr)
        return 1

    args.dir.mkdir(parents=True, exist_ok=True)
    verified = downloaded = failed = 0
    for item in fonts:
        name = item["file"]
        target = args.dir / name
        if target.is_file() and sha256_file(target) == item["sha256"]:
            print(f"[ok] {name} (cached, sha256 verified)")
            verified += 1
            continue
        if args.check:
            state = f"[fail] {name}: sha256 mismatch" if target.is_file() else f"[missing] {name}"
            print(state, file=sys.stderr)
            failed += 1
            continue
        print(f"[fetch] {name} ({item.get('bytes', 0)} bytes) <- {item['url']}", flush=True)
        try:
            fetch_font(item, target)
        except (OSError, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile) as exc:
            print(f"Error: failed to fetch {name}: {exc}", file=sys.stderr)
            print(
                f"Hint: check network connectivity/proxy, or copy verified OFL TTF files into {args.dir}.\n"
                "      deck-designer works offline without .fonts/ "
                "(embedding/local font rendering will skip gracefully).",
                file=sys.stderr,
            )
            failed += 1
            continue
        print(f"[ok] {name} (downloaded, sha256 verified)")
        downloaded += 1

    license_file = args.dir / "OFL.txt"
    if not args.check:
        license_file.write_text(OFL_TEXT, encoding="utf-8", newline="\n")
        print("[ok] OFL.txt (SIL Open Font License 1.1)")
    elif license_file.is_file():
        print("[ok] OFL.txt")
    else:
        print("[missing] OFL.txt (run scripts/fetch_fonts.py without --check to generate)", file=sys.stderr)
        failed += 1

    if failed:
        print(
            f"Font verification incomplete: {verified} cached, {downloaded} downloaded, "
            f"{failed} failed (total {len(fonts)}).",
            file=sys.stderr,
        )
        return 1
    print(f"All {len(fonts)} pinned fonts verified in {args.dir} ({verified} cached, {downloaded} downloaded).")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if sys.platform == "win32":
            stream.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
