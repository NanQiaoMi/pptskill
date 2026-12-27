#!/usr/bin/env bash
# Kept for existing commands; the work is done by fetch_fonts.py, which also runs on Windows.
set -euo pipefail
script="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/fetch_fonts.py"
for python in python3 python; do
  # Run it rather than look it up: on Windows, python3 can be a Store stub that never starts.
  if "$python" -c '' >/dev/null 2>&1; then
    exec "$python" "$script" "$@"
  fi
done
echo "Error: Python 3 is required to fetch fonts." >&2
exit 1
