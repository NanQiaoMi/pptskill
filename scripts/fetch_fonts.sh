#!/usr/bin/env bash
# Fetch and verify pinned OFL-1.1 static TrueType fonts defined in fonts.lock.json.
#
# Usage:
#   scripts/fetch_fonts.sh [--check] [--dir <fonts_dir>] [--lock <lock_file>]
#
# Idempotent and offline-safe:
# - Existing files whose SHA-256 matches fonts.lock.json are skipped without network access.
# - --check verifies all pinned fonts and OFL.txt locally without attempting any downloads.
# - Missing files in offline environments emit an actionable message instead of leaving partial files.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
LOCK_FILE="${REPO_ROOT}/fonts.lock.json"
FONTS_DIR="${REPO_ROOT}/.fonts"
CHECK_ONLY=0

usage() {
  cat <<'EOF'
Usage: scripts/fetch_fonts.sh [options]

Download and verify pinned OFL-1.1 static TrueType fonts into .fonts/.

Options:
  --check           Verify existing files against fonts.lock.json without downloading
  --dir <path>      Target font directory (default: <repo>/.fonts)
  --lock <path>     Path to fonts.lock.json (default: <repo>/fonts.lock.json)
  -h, --help        Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --check)
      CHECK_ONLY=1
      shift
      ;;
    --dir)
      [[ $# -ge 2 ]] || { echo "Error: --dir requires a path" >&2; exit 2; }
      FONTS_DIR="$2"
      shift 2
      ;;
    --lock)
      [[ $# -ge 2 ]] || { echo "Error: --lock requires a path" >&2; exit 2; }
      LOCK_FILE="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Error: unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ ! -f "${LOCK_FILE}" ]]; then
  echo "Error: lock file not found: ${LOCK_FILE}" >&2
  exit 1
fi

PYTHON_BIN=""
if command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="python"
else
  echo "Error: python3 is required to parse ${LOCK_FILE} and verify SHA-256 checksums." >&2
  exit 1
fi

sha256_file() {
  "${PYTHON_BIN}" - "$1" <<'PY'
import hashlib, sys
h = hashlib.sha256()
with open(sys.argv[1], "rb") as fh:
    for chunk in iter(lambda: fh.read(1024 * 1024), b""):
        h.update(chunk)
print(h.hexdigest())
PY
}

extract_member() {
  "${PYTHON_BIN}" - "$1" "$2" "$3" <<'PY'
import sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as archive:
    data = archive.read(sys.argv[2])
with open(sys.argv[3], "wb") as out:
    out.write(data)
PY
}

write_ofl_license() {
  local out_file="$1"
  local tmp_file="${out_file}.tmp.$$"
  cat > "${tmp_file}" <<'EOF'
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
EOF
  mv -f "${tmp_file}" "${out_file}"
}

download_url() {
  local url="$1"
  local dest="$2"
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL --retry 2 --retry-delay 1 --connect-timeout 10 --max-time 120 \
      -o "${dest}" "${url}"
  else
    "${PYTHON_BIN}" - "$url" "$dest" <<'PY'
import sys, urllib.request
req = urllib.request.Request(sys.argv[1], headers={"User-Agent": "deck-designer-fetch-fonts/1.0"})
with urllib.request.urlopen(req, timeout=60) as resp, open(sys.argv[2], "wb") as out:
    while True:
        chunk = resp.read(1024 * 1024)
        if not chunk:
            break
        out.write(chunk)
PY
  fi
}

mkdir -p "${FONTS_DIR}"

LOCK_ROWS="$("${PYTHON_BIN}" - "${LOCK_FILE}" <<'PY'
import json, sys
with open(sys.argv[1], "r", encoding="utf-8") as fh:
    data = json.load(fh)
for item in data.get("fonts", []):
    print(f"{item['file']}\t{item['sha256']}\t{item['url']}\t{item.get('bytes', 0)}\t{item.get('archive_member', '-')}\t{item.get('archive_sha256', '-')}")
PY
)"

if [[ -z "${LOCK_ROWS}" ]]; then
  echo "Error: no font entries found in ${LOCK_FILE}" >&2
  exit 1
fi

TOTAL=0
VERIFIED=0
DOWNLOADED=0
FAILED=0

while IFS=$'\t' read -r filename expected_sha url expected_bytes member archive_sha; do
  [[ -n "${filename}" ]] || continue
  TOTAL=$((TOTAL + 1))
  target="${FONTS_DIR}/${filename}"

  if [[ -f "${target}" ]]; then
    actual_sha="$(sha256_file "${target}")"
    if [[ "${actual_sha}" == "${expected_sha}" ]]; then
      echo "[ok] ${filename} (cached, sha256 verified)"
      VERIFIED=$((VERIFIED + 1))
      continue
    fi
    if [[ "${CHECK_ONLY}" -eq 1 ]]; then
      echo "[fail] ${filename}: sha256 mismatch (expected ${expected_sha}, got ${actual_sha})" >&2
      FAILED=$((FAILED + 1))
      continue
    fi
    echo "[warn] ${filename}: existing file failed sha256 verification; re-downloading..." >&2
  elif [[ "${CHECK_ONLY}" -eq 1 ]]; then
    echo "[missing] ${filename}" >&2
    FAILED=$((FAILED + 1))
    continue
  fi

  tmp_file="${target}.tmp.$$"
  rm -f "${tmp_file}"
  echo "[fetch] ${filename} (${expected_bytes} bytes) <- ${url}"
  if ! download_url "${url}" "${tmp_file}"; then
    rm -f "${tmp_file}"
    echo "Error: failed to download ${filename} from ${url}." >&2
    echo "Hint: check network connectivity/proxy, or copy verified OFL TTF files into ${FONTS_DIR}." >&2
    echo "      deck-designer works offline without .fonts/ (embedding/local font rendering will skip gracefully)." >&2
    FAILED=$((FAILED + 1))
    continue
  fi

  if [[ "${member}" != "-" ]]; then
    # Published only as an archive: check the archive, then take the one pinned file out of it.
    if [[ "$(sha256_file "${tmp_file}")" != "${archive_sha}" ]] \
      || ! extract_member "${tmp_file}" "${member}" "${tmp_file}.member"; then
      rm -f "${tmp_file}" "${tmp_file}.member"
      echo "Error: archive for ${filename} failed sha256 verification or lacks ${member}." >&2
      FAILED=$((FAILED + 1))
      continue
    fi
    mv -f "${tmp_file}.member" "${tmp_file}"
  fi

  actual_sha="$(sha256_file "${tmp_file}")"
  if [[ "${actual_sha}" != "${expected_sha}" ]]; then
    rm -f "${tmp_file}"
    echo "Error: sha256 mismatch for downloaded ${filename} (expected ${expected_sha}, got ${actual_sha})" >&2
    FAILED=$((FAILED + 1))
    continue
  fi

  mv -f "${tmp_file}" "${target}"
  echo "[ok] ${filename} (downloaded, sha256 verified)"
  DOWNLOADED=$((DOWNLOADED + 1))
done <<< "${LOCK_ROWS}"

OFL_PATH="${FONTS_DIR}/OFL.txt"
if [[ "${CHECK_ONLY}" -eq 1 ]]; then
  if [[ ! -f "${OFL_PATH}" ]]; then
    echo "[missing] OFL.txt (run scripts/fetch_fonts.sh without --check to generate)" >&2
    FAILED=$((FAILED + 1))
  else
    echo "[ok] OFL.txt"
  fi
else
  write_ofl_license "${OFL_PATH}"
  echo "[ok] OFL.txt (SIL Open Font License 1.1)"
fi

if [[ "${FAILED}" -gt 0 ]]; then
  echo "Font verification incomplete: ${VERIFIED} cached, ${DOWNLOADED} downloaded, ${FAILED} failed (total ${TOTAL})." >&2
  exit 1
fi

echo "All ${TOTAL} pinned fonts verified in ${FONTS_DIR} (${VERIFIED} cached, ${DOWNLOADED} downloaded)."
