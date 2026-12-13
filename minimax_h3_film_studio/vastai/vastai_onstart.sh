#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -z "${H3_DATA_ROOT:-}" ]]; then
  if command -v mountpoint >/dev/null 2>&1 && mountpoint -q /data; then H3_DATA_ROOT=/data/h3_film_studio; else H3_DATA_ROOT="${WORKSPACE:-/workspace}/h3_film_studio_data"; fi
fi
RUNTIME_ENV="$H3_DATA_ROOT/runtime/runtime.env"
NEEDS_SETUP=0
if [[ ! -f "$RUNTIME_ENV" ]]; then
  NEEDS_SETUP=1
else
  # shellcheck disable=SC1090
  source "$RUNTIME_ENV"
  [[ -f "${COMFYUI_DIR:-}/main.py" ]] || NEEDS_SETUP=1
  [[ -d "${COMFYUI_DIR:-}/custom_nodes/ComfyUI-H3-Film-Studio" ]] || NEEDS_SETUP=1
  [[ -f "${H3_STUDIO_HOME:-$SCRIPT_DIR/..}/start_studio.py" ]] || NEEDS_SETUP=1
fi
if [[ "$NEEDS_SETUP" == "1" ]]; then
  bash "$SCRIPT_DIR/setup_vastai.sh"
fi
bash "$SCRIPT_DIR/start_services.sh"
