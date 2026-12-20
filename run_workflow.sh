#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="${ROOT}/.venv/bin/python"
IMAGE="${PRECON_IMAGE:-precon_all:local}"
FS_LICENSE_FILE="${FS_LICENSE_FILE:-${ROOT}/license.txt}"
DATA_MOUNT="${DATA_MOUNT:-${ROOT}}"
STANDARDS="${ROOT}/repos/precon_all/standards/cat"

die() { echo "ERROR: $*" >&2; exit 1; }

ensure_image() {
  if ! docker image inspect "${IMAGE}" >/dev/null 2>&1; then
    echo "Image ${IMAGE} not found. Trying mirror docker.1ms.run ..."
    docker pull docker.1ms.run/neurabenn/precon_all:latest || die "Pull failed; build/load precon_all image manually and set PRECON_IMAGE."
    docker tag docker.1ms.run/neurabenn/precon_all:latest "${IMAGE}"
  fi
}

ensure_license() {
  [[ -f "${FS_LICENSE_FILE}" ]] || die "FreeSurfer license not found: ${FS_LICENSE_FILE} (set FS_LICENSE_FILE)."
}

run_precon() {
  local input="$1" mode_flags="$2" log="$3"
  mkdir -p "$(dirname "${log}")"
  local rel="${input#${ROOT}/}"
  docker run --rm --platform linux/amd64 \
    -v "${DATA_MOUNT}:/data" \
    -v "${FS_LICENSE_FILE}:/opt/freesurfer-6.0.0/license.txt:ro" \
    -e PCP_PATH=/data/repos/precon_all \
    -e FS_LICENSE=/opt/freesurfer-6.0.0/license.txt \
    --entrypoint bash "${IMAGE}" -lc \
    "cd /data/$(dirname "${rel}") && surfing_safari.sh -i $(basename "${rel}") -r precon_all -a cat ${mode_flags}" \
    2>&1 | tee "${log}"
}

export_stl() {
  local subject_dir="$1" out_dir="$2" scale="$3" brain_mask="$4"
  "${PY}" "${ROOT}/scripts/export_printable.py" \
    --subject-dir "${subject_dir}" \
    --brain-mask "${brain_mask}" \
    --out-dir "${out_dir}" --scale "${scale}"
}

cmd_demo() {
  local scale="1.0" force="0"
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --scale) scale="$2"; shift 2 ;;
      --force) force="1"; shift ;;
      *) die "Unknown demo option: $1" ;;
    esac
  done
  ensure_image; ensure_license
  [[ -x "${PY}" ]] || die "Missing .venv. Run: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"
  "${PY}" "${ROOT}/scripts/prepare_catlas_standard.py"
  mkdir -p "${ROOT}/work/run_catlas" "${ROOT}/work/logs"
  local subj="${ROOT}/work/run_catlas/catlas_template_T1w"
  if [[ "${force}" == "1" || ! -f "${subj}/surf/lh.pial" || ! -f "${subj}/surf/rh.pial" ]]; then
    rm -rf "${subj}"
    run_precon "${ROOT}/work/run_catlas/catlas_template_T1w.nii.gz" "-n" "${ROOT}/work/logs/precon_all_catlas.log"
  else
    echo "Reusing existing precon_all output (use --force to rerun)."
  fi
  export_stl "${subj}" "${ROOT}/exports/catlas_demo" "${scale}" "${STANDARDS}/extraction/brain_mask.nii.gz"
}

cmd_subject() {
  [[ $# -ge 1 ]] || die "Usage: $0 subject <brain_extracted_T1w.nii.gz> [--scale 1.0] [--force]"
  local input="$1"; shift
  [[ -f "${input}" ]] || die "Input not found: ${input}"
  local scale="1.0" force="0"
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --scale) scale="$2"; shift 2 ;;
      --force) force="1"; shift ;;
      *) die "Unknown subject option: $1" ;;
    esac
  done
  ensure_image; ensure_license
  local base; base="$(basename "${input}")"; base="${base/.nii.gz/}"
  local dir="${ROOT}/work/run_subject"
  mkdir -p "${dir}" "${ROOT}/work/logs"
  cp "${input}" "${dir}/${base}.nii.gz"
  local subj="${dir}/${base}"
  if [[ "${force}" == "1" || ! -f "${subj}/surf/lh.pial" || ! -f "${subj}/surf/rh.pial" ]]; then
    rm -rf "${subj}"
    run_precon "${dir}/${base}.nii.gz" "-n" "${ROOT}/work/logs/precon_all_${base}.log"
  fi
  export_stl "${subj}" "${ROOT}/exports/${base}" "${scale}" "${subj}/mri/brainmask.nii.gz"
}

case "${1:-demo}" in
  demo) shift || true; cmd_demo "$@" ;;
  subject) shift; cmd_subject "$@" ;;
  *) die "Usage: $0 {demo|subject} ..." ;;
esac
