#!/usr/bin/env bash
# Fast deterministic state reset for self-hosted WebArena (reddit via Postgres TEMPLATE, shopping via clean image).
set -euo pipefail

MODE="${1:-all}"

reset_reddit() {
  local c="${REDDIT_CONTAINER:-forum}"
  if ! docker ps --format '{{.Names}}' | grep -qx "$c"; then
    echo "Reddit container '$c' is not running" >&2
    return 1
  fi
  local t0 t1 has_tpl
  t0=$(date +%s%3N)
  has_tpl=$(docker exec "$c" su -s /bin/bash postgres -c "psql -d postgres -tAc \"SELECT 1 FROM pg_database WHERE datname='postmill_clean';\"" | tr -d '[:space:]')
  if [ "$has_tpl" != "1" ]; then
    docker exec "$c" su -s /bin/bash postgres -c 'psql -d postgres -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='\''postmill'\'' AND pid <> pg_backend_pid();" -c "CREATE DATABASE postmill_clean WITH TEMPLATE postmill OWNER postmill;"' >/dev/null
  else
    docker exec "$c" su -s /bin/bash postgres -c 'psql -d postgres -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='\''postmill'\'' AND pid <> pg_backend_pid();" -c "DROP DATABASE IF EXISTS postmill;" -c "CREATE DATABASE postmill WITH TEMPLATE postmill_clean OWNER postmill;"' >/dev/null
  fi
  t1=$(date +%s%3N)
  echo "RESET_SITE=reddit RESET_MS=$((t1 - t0))"
}

reset_shopping() {
  local c="${SHOPPING_CONTAINER:-shopping}"
  local port="${SHOPPING_PORT:-7770}"
  local clean_img="${SHOPPING_CLEAN_IMAGE:-webarena-shopping-clean:local}"
  if ! docker image inspect "$clean_img" >/dev/null 2>&1; then
    echo "Clean shopping image '$clean_img' missing; commit configured shopping container first" >&2
    return 1
  fi
  local t0 t1 ready=0
  t0=$(date +%s%3N)
  (
    flock -w 180 9
    local cid
    cid=$(docker ps -aq -f "name=^/${c}$" || true)
    if [ -n "$cid" ]; then
      docker rm -f -v "$cid" >/dev/null 2>&1 || true
    fi
    for _ in $(seq 1 30); do
      cid=$(docker ps -aq -f "name=^/${c}$" || true)
      [ -z "$cid" ] && break
      docker rm -f -v "$cid" >/dev/null 2>&1 || true
      sleep 1
    done
    docker run -d --name "$c" -p "${port}:80" "$clean_img" >/dev/null
  ) 9>/tmp/wa_shopping_docker.lock
  for _ in $(seq 1 90); do
    if [ "$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:${port}/" || true)" = "200" ]; then
      ready=1
      break
    fi
    sleep 1
  done
  if [ "$ready" != "1" ]; then
    echo "Shopping container '$c' on port ${port} failed to become ready within 90s" >&2
    return 1
  fi
  t1=$(date +%s%3N)
  echo "RESET_SITE=shopping RESET_MS=$((t1 - t0))"
}

case "$MODE" in
  reddit)
    reset_reddit
    ;;
  shopping)
    reset_shopping
    ;;
  all|snapshot)
    reset_reddit
    reset_shopping
    ;;
  *)
    echo "Usage: $0 {reddit|shopping|all|snapshot}" >&2
    exit 2
    ;;
esac
