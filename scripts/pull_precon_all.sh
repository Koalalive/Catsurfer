#!/usr/bin/env bash
set -euo pipefail

IMAGE="${PRECON_IMAGE:-precon_all:local}"
if docker image inspect "${IMAGE}" >/dev/null 2>&1; then
  echo "Image ${IMAGE} already present."
  exit 0
fi

for prefix in docker.1ms.run docker.xuanyuan.me docker.m.daocloud.io dockerproxy.net; do
  echo "Trying ${prefix}/neurabenn/precon_all:latest ..."
  if docker pull "${prefix}/neurabenn/precon_all:latest"; then
    docker tag "${prefix}/neurabenn/precon_all:latest" "${IMAGE}"
    echo "Tagged as ${IMAGE}."
    exit 0
  fi
done

echo "All mirrors failed. Try: docker pull neurabenn/precon_all:latest (with working network) then docker tag neurabenn/precon_all:latest ${IMAGE}." >&2
exit 1
