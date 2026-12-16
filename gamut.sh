#!/usr/bin/env bash
set -euo pipefail
if [ -d "$HOME/.local/bin" ]; then
  export PATH="$HOME/.local/bin:$PATH"
fi
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CMD="${1:-start}"
if [ "$#" -gt 0 ]; then
  shift
fi
exec python3 "$REPO_DIR/scripts/gamut_dev.py" "$CMD" "$@"
