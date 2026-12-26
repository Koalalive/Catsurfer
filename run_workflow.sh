#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="${CATSURFER_PYTHON:-${ROOT}/.venv/bin/python}"
if ! command -v "$PY" >/dev/null 2>&1; then
  echo "Create .venv and install requirements.txt, or set CATSURFER_PYTHON." >&2
  exit 1
fi
case "${1:-}" in
  surfaces) shift; exec "$PY" "$ROOT/scripts/export_printable.py" "$@" ;;
  mask) shift; exec "$PY" "$ROOT/scripts/mask_to_printable.py" "$@" ;;
  verify) shift; exec "$PY" "$ROOT/scripts/verify_exports.py" "$@" ;;
  catalog) shift; exec "$PY" "$ROOT/scripts/catalog.py" "$@" ;;
  *) exec "$PY" "$ROOT/scripts/workflow.py" "$@" ;;
esac
