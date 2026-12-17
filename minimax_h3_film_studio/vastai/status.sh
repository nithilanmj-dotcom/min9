#!/usr/bin/env bash
set -u
if [[ -z "${H3_DATA_ROOT:-}" ]]; then
  if command -v mountpoint >/dev/null 2>&1 && mountpoint -q /data; then H3_DATA_ROOT=/data/h3_film_studio; else H3_DATA_ROOT="${WORKSPACE:-/workspace}/h3_film_studio_data"; fi
fi
if [[ -f "$H3_DATA_ROOT/runtime/runtime.env" ]]; then
  source "$H3_DATA_ROOT/runtime/runtime.env"
fi
H3_COMFYUI_URL="${H3_COMFYUI_URL:-http://127.0.0.1:8188}"
H3_STUDIO_PORT="${H3_STUDIO_PORT:-8501}"
printf '\n== GPU ==\n'
nvidia-smi || true
printf '\n== Disk ==\n'
df -h / /workspace /data 2>/dev/null || true
printf '\n== Services ==\n'
curl -sS -o /dev/null -w 'ComfyUI HTTP: %{http_code}\n' "$H3_COMFYUI_URL/system_stats" || true
curl -sS -o /dev/null -w 'Studio HTTP: %{http_code}\n' "http://127.0.0.1:$H3_STUDIO_PORT/_stcore/health" || true
printf '\n== H3 model files ==\n'
find "$H3_DATA_ROOT/models" -maxdepth 2 -type f \( -iname '*minimax*h3*' -o -iname '*qwen3vl*' \) -printf '%p (%s bytes)\n' 2>/dev/null || true
printf '\n== Latest logs ==\n'
for f in "$H3_DATA_ROOT"/logs/comfyui.log "$H3_DATA_ROOT"/logs/studio.log; do
  if [[ -f "$f" ]]; then echo "--- $f"; tail -n 15 "$f"; fi
done
