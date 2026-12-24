#!/usr/bin/env bash
# Fast per-episode container recreate for isolated Ubuntu OSWorld Desktop (<10s target).
set -euo pipefail

IMAGE_NAME="${OSWORLD_DESKTOP_IMAGE:-osworld-desktop:local}"
CONTAINER_NAME="${OSWORLD_DESKTOP_CONTAINER:-osworld-desktop}"
SERVER_PORT="${OSWORLD_SERVER_PORT:-5000}"
CHROME_PORT="${OSWORLD_CHROME_PORT:-9222}"
MITM_CERT="${OSWORLD_MITM_CERT:-$HOME/.mitmproxy/mitmproxy-ca-cert.pem}"

docker rm -f "${CONTAINER_NAME}" >/dev/null 2>&1 || true

DOCKER_ARGS=(
  -d
  --name "${CONTAINER_NAME}"
  --shm-size=2g
  --security-opt seccomp=unconfined
  -p "127.0.0.1:${SERVER_PORT}:5000"
  -p "127.0.0.1:${CHROME_PORT}:9222"
)

if [ -f "${MITM_CERT}" ]; then
  DOCKER_ARGS+=(-v "${MITM_CERT}:/tmp/mitmproxy-ca.crt:ro")
fi

docker run "${DOCKER_ARGS[@]}" "${IMAGE_NAME}" >/dev/null

# Wait until OSWorld Flask server + AT-SPI desktop responds on /terminal
for _ in $(seq 1 100); do
  if curl -fsS "http://127.0.0.1:${SERVER_PORT}/terminal" >/dev/null 2>&1; then
    exit 0
  fi
  sleep 0.2
done

echo "ERROR: ${CONTAINER_NAME} failed to become ready on port ${SERVER_PORT}" >&2
docker logs "${CONTAINER_NAME}" | tail -n 30 >&2 || true
exit 1
