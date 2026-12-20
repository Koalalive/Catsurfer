#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "${ROOT}/repos"

clone_if_missing() {
  local url="$1" dest="$2"
  if [[ ! -d "${dest}/.git" ]]; then
    git clone --depth 1 "${url}" "${dest}"
  fi
  find "${dest}" -name '._*' -delete 2>/dev/null || true
  find "${dest}" -name '.DS_Store' -delete 2>/dev/null || true
}

clone_if_missing https://github.com/CerebralSystemsLab/CATLAS.git "${ROOT}/repos/CATLAS"
clone_if_missing https://github.com/neurabenn/precon_all.git "${ROOT}/repos/precon_all"

echo "CATLAS:"
ls -lh "${ROOT}/repos/CATLAS/CatT1avg.nii" "${ROOT}/repos/CATLAS/TPM.nii" "${ROOT}/repos/CATLAS/CATLAS.nii"
echo "precon_all scripts:"
ls "${ROOT}/repos/precon_all/bin" | head
