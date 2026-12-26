#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "${ROOT}/repos"

clone_if_missing() {
  local url="$1" dest="$2" revision="$3" head
  if [[ -e "${dest}/.git" ]]; then
    head="$(git -C "$dest" rev-parse HEAD)"
    if [[ "$head" != "$revision" ]]; then
      printf 'Keeping existing %s at %s (tested with %s)\n' "$dest" "$head" "$revision" >&2
    fi
    return
  fi
  # Use the tested files even if the upstream default branch has advanced.
  git clone --depth 1 --no-checkout "$url" "$dest"
  if ! git -C "$dest" cat-file -e "$revision^{commit}" 2>/dev/null; then
    git -C "$dest" fetch --depth 1 origin "$revision"
  fi
  git -C "$dest" checkout --detach "$revision"
}

clone_if_missing https://github.com/CerebralSystemsLab/CATLAS.git "${ROOT}/repos/CATLAS" \
  c1e43a42986f439cb3af309caaa276a24f906f47
clone_if_missing https://github.com/neurabenn/precon_all.git "${ROOT}/repos/precon_all" \
  d8ca2099c09325ee23f4f6e8d37250f9da6248f5

echo "CATLAS:"
ls -lh "${ROOT}/repos/CATLAS/CatT1avg.nii" "${ROOT}/repos/CATLAS/TPM.nii" "${ROOT}/repos/CATLAS/CATLAS.nii"
echo "precon_all scripts:"
ls -l "${ROOT}/repos/precon_all/bin/surfing_safari.sh"
