#!/usr/bin/env bash
set -euo pipefail

IMAGE="${PRECON_IMAGE:-precon_all:local}"
SOURCE="${PRECON_SOURCE:-neurabenn/precon_all:latest}"
if [[ -n "$(docker image ls --quiet "$IMAGE")" ]]; then
  echo "Using existing image $IMAGE"
  exit 0
fi
docker pull --platform linux/amd64 "$SOURCE"
if [[ "$SOURCE" != "$IMAGE" ]]; then
  docker tag "$SOURCE" "$IMAGE"
fi
echo "Ready to use $IMAGE"
