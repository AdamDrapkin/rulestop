#!/usr/bin/env bash
# Log why you are about to merge, push or deploy, and read the rules for it.
here="$(cd "$(dirname "$0")" && pwd)"
py=python3; "$py" -BEsS -c '' 2>/dev/null || py=python       # Windows installs often have only "python"
exec "$py" -BEsS "$here/gate.py" "$@"
# rulestop: whole
