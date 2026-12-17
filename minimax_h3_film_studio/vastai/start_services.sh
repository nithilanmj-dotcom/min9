#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STUDIO_HOME="$(cd "$SCRIPT_DIR/.." && pwd)"

# Resolve the data root in the same way as setup; prefer an attached Vast volume.
if [[ -z "${H3_DATA_ROOT:-}" ]]; then
  if command -v mountpoint >/dev/null 2>&1 && mountpoint -q /data; then H3_DATA_ROOT=/data/h3_film_studio; else H3_DATA_ROOT="${WORKSPACE:-/workspace}/h3_film_studio_data"; fi
fi
RUNTIME_ENV="$H3_DATA_ROOT/runtime/runtime.env"
if [[ ! -f "$RUNTIME_ENV" ]]; then
  echo "Runtime config missing. Run: bash $STUDIO_HOME/vastai/setup_vastai.sh" >&2
  exit 1
fi
# shellcheck disable=SC1090
source "$RUNTIME_ENV"
mkdir -p "$H3_DATA_ROOT/logs" "$H3_COMFYUI_OUTPUT_DIR" "$H3_COMFYUI_INPUT_DIR" "$H3_FILM_STUDIO_DATA"

# ComfyUI: do not start a duplicate if a working server already exists.
if curl -fsS "$H3_COMFYUI_URL/system_stats" >/dev/null 2>&1; then
  echo "ComfyUI already responds at $H3_COMFYUI_URL"
else
  if [[ "${H3_REQUIRE_EXISTING_COMFYUI:-0}" == "1" ]]; then
    echo "Waiting for the template-managed ComfyUI at $H3_COMFYUI_URL..."
    for i in $(seq 1 60); do
      curl -fsS --max-time 5 "$H3_COMFYUI_URL/system_stats" >/dev/null 2>&1 && break
      sleep 2
    done
    if ! curl -fsS --max-time 5 "$H3_COMFYUI_URL/system_stats" >/dev/null 2>&1; then
      echo "ERROR: Template-managed ComfyUI is not responding at $H3_COMFYUI_URL; refusing to start a duplicate. Start it and retry." >&2
      exit 1
    fi
  else
    if [[ ! -f "$COMFYUI_DIR/main.py" ]]; then echo "ComfyUI main.py missing: $COMFYUI_DIR" >&2; exit 1; fi
    echo "Starting ComfyUI..."
    cd "$COMFYUI_DIR"
    nohup "$COMFYUI_PYTHON" main.py \
      --listen 0.0.0.0 \
      --port "$H3_COMFYUI_PORT" \
      --output-directory "$H3_COMFYUI_OUTPUT_DIR" \
      --input-directory "$H3_COMFYUI_INPUT_DIR" \
      > "$H3_DATA_ROOT/logs/comfyui.log" 2>&1 < /dev/null &
    echo $! > "$H3_DATA_ROOT/runtime/comfyui.pid"
  fi

fi

# Wait for ComfyUI API to become ready. H3 model loading occurs when a workflow runs.
for i in $(seq 1 120); do
  if curl -fsS "$H3_COMFYUI_URL/system_stats" >/dev/null 2>&1; then break; fi
  sleep 2
done
if ! curl -fsS "$H3_COMFYUI_URL/system_stats" >/dev/null 2>&1; then
  echo "ComfyUI did not become ready. Inspect $H3_DATA_ROOT/logs/comfyui.log" >&2
  exit 1
fi

# Start Streamlit on all interfaces so Vast's mapped port can reach it.
if curl -fsS "http://127.0.0.1:$H3_STUDIO_PORT/_stcore/health" >/dev/null 2>&1; then
  echo "Film Studio already responds on port $H3_STUDIO_PORT"
else
  cd "$H3_STUDIO_HOME"
  nohup "$H3_DATA_ROOT/runtime/studio-venv/bin/python" start_studio.py \
    > "$H3_DATA_ROOT/logs/studio.log" 2>&1 < /dev/null &
  echo $! > "$H3_DATA_ROOT/runtime/studio.pid"
fi

for i in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:$H3_STUDIO_PORT/_stcore/health" >/dev/null 2>&1; then break; fi
  sleep 1
done

if ! curl -fsS "http://127.0.0.1:$H3_STUDIO_PORT/_stcore/health" >/dev/null 2>&1; then
  echo "Film Studio did not become ready. Inspect $H3_DATA_ROOT/logs/studio.log" >&2
  exit 1
fi

cat <<EOF

MiniMax H3 Film Studio services
-------------------------------
Studio UI:  http://127.0.0.1:$H3_STUDIO_PORT
ComfyUI:    $H3_COMFYUI_URL
Project data: $H3_FILM_STUDIO_DATA
Models:       $H3_MODEL_ROOT
Comfy output: $H3_COMFYUI_OUTPUT_DIR

In Vast.ai, open the mapped TCP port $H3_STUDIO_PORT for the Studio UI.
Open mapped TCP port $H3_COMFYUI_PORT for ComfyUI.
Logs: $H3_DATA_ROOT/logs/
EOF
