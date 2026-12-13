#!/usr/bin/env bash
set -Eeuo pipefail
if [[ -z "${H3_DATA_ROOT:-}" ]]; then
  if command -v mountpoint >/dev/null 2>&1 && mountpoint -q /data; then H3_DATA_ROOT=/data/h3_film_studio; else H3_DATA_ROOT="${WORKSPACE:-/workspace}/h3_film_studio_data"; fi
fi
for name in studio comfyui; do
  pidfile="$H3_DATA_ROOT/runtime/$name.pid"
  if [[ -f "$pidfile" ]]; then
    pid="$(cat "$pidfile" 2>/dev/null || true)"
    if [[ "$pid" =~ ^[0-9]+$ ]] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid" || true
      echo "Stopped $name (PID $pid)"
    fi
    rm -f "$pidfile"
  fi
done
