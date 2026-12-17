#!/usr/bin/env bash
set -Eeuo pipefail

# Attach Film Studio to Vast's official, preconfigured MiniMax H3 ComfyUI template.
# It reuses a running ComfyUI API and avoids intentionally starting a duplicate.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKSPACE="${WORKSPACE:-/workspace}"

if [[ -z "${H3_DATA_ROOT:-}" ]]; then
  if command -v mountpoint >/dev/null 2>&1 && mountpoint -q /data; then
    H3_DATA_ROOT=/data/h3_film_studio
  else
    H3_DATA_ROOT="$WORKSPACE/h3_film_studio_data"
    echo "WARNING: /data is not mounted; project data will be on instance storage."
  fi
fi

# Find the ComfyUI installation supplied by the Vast model template.
if [[ -z "${COMFYUI_DIR:-}" ]]; then
  for candidate in "$WORKSPACE/ComfyUI" "$WORKSPACE/comfyui" /root/ComfyUI /opt/ComfyUI /app/ComfyUI; do
    if [[ -f "$candidate/main.py" && -d "$candidate/comfy" ]]; then
      COMFYUI_DIR="$candidate"; break
    fi
  done
fi
if [[ -z "${COMFYUI_DIR:-}" ]]; then
  for base in "$WORKSPACE" /root /opt /app; do
    [[ -d "$base" ]] || continue
    while IFS= read -r main_py; do
      candidate="$(dirname "$main_py")"
      if [[ -d "$candidate/comfy" && -f "$candidate/nodes.py" ]]; then
        COMFYUI_DIR="$candidate"; break 2
      fi
    done < <(find "$base" -maxdepth 5 -type f -name main.py 2>/dev/null)
  done
fi
if [[ -z "${COMFYUI_DIR:-}" ]]; then
  echo "Could not locate Vast's ComfyUI folder. Set COMFYUI_DIR=/path/to/ComfyUI and rerun." >&2
  exit 1
fi
export COMFYUI_DIR

if [[ -z "${COMFYUI_PYTHON:-}" ]]; then
  if [[ -x "$COMFYUI_DIR/.venv/bin/python" ]]; then
    COMFYUI_PYTHON="$COMFYUI_DIR/.venv/bin/python"
  elif [[ -x "$COMFYUI_DIR/venv/bin/python" ]]; then
    COMFYUI_PYTHON="$COMFYUI_DIR/venv/bin/python"
  else
    COMFYUI_PYTHON="$(command -v python3 || true)"
  fi
fi
if [[ -z "$COMFYUI_PYTHON" ]]; then
  echo "Could not locate Python. Set COMFYUI_PYTHON to the Python used by ComfyUI." >&2
  exit 1
fi
export COMFYUI_PYTHON

COMFYUI_PORT="${H3_COMFYUI_PORT:-8188}"
export H3_COMFYUI_PORT="$COMFYUI_PORT"
export H3_COMFYUI_URL="${H3_COMFYUI_URL:-http://127.0.0.1:${COMFYUI_PORT}}"

# Wait up to one minute for the Vast model-template ComfyUI service.
for _ in $(seq 1 30); do
  curl -fsS "$H3_COMFYUI_URL/system_stats" >/dev/null 2>&1 && break
  sleep 2
done

# If API is live, read its input/output dirs from the running process arguments.
if curl -fsS "$H3_COMFYUI_URL/system_stats" >/dev/null 2>&1; then
  echo "Found the existing Vast ComfyUI API at $H3_COMFYUI_URL; attaching Studio to it."
  readarray -t COMFY_PATHS < <("$COMFYUI_PYTHON" - "$COMFYUI_DIR" <<'PY'
import glob, os, shlex, sys
root = os.path.realpath(sys.argv[1])
for proc in glob.glob('/proc/[0-9]*/cmdline'):
    try:
        raw = open(proc, 'rb').read()
        args = [x.decode(errors='replace') for x in raw.split(b'\0') if x]
    except Exception:
        continue
    try:
        cwd = os.readlink(os.path.join(os.path.dirname(proc), 'cwd'))
    except OSError:
        continue
    if not any(a.endswith('main.py') and os.path.realpath(os.path.join(cwd, a)) == os.path.join(root, 'main.py') for a in args):
        continue
    def get(flag, fallback):
        try: value = args[args.index(flag) + 1]
        except (ValueError, IndexError):
            value = next ( (a.split('=', 1)[1] for a in args if a.startswith(flag + '=')), fallback)
        return os.path.abspath(os.path.join(cwd, value))
    print(get('--input-directory', os.path.join(root, 'input')))
    print(get('--output-directory', os.path.join(root, 'output')))
    break
else:
    print(os.path.join(root, 'input'))
    print(os.path.join(root, 'output'))
PY
  )
  export H3_COMFYUI_INPUT_DIR="${H3_COMFYUI_INPUT_DIR:-${COMFY_PATHS[0]}}"
  export H3_COMFYUI_OUTPUT_DIR="${H3_COMFYUI_OUTPUT_DIR:-${COMFY_PATHS[1]}}"
else
  echo "ERROR: No ComfyUI API found at $H3_COMFYUI_URL. Start the Vast template first, or set H3_COMFYUI_PORT and H3_COMFYUI_URL to its actual local address. Refusing to launch a duplicate." >&2
  exit 1
fi

export H3_DATA_ROOT
export H3_REQUIRE_EXISTING_COMFYUI=1
bash "$SCRIPT_DIR/setup_vastai.sh"
bash "$SCRIPT_DIR/start_services.sh"

MODEL_NAME="minimax_h3_ref2va_pruned_bf16.safetensors"
if [[ -f "$COMFYUI_DIR/models/diffusion_models/$MODEL_NAME" || -f "$H3_DATA_ROOT/models/diffusion_models/$MODEL_NAME" ]]; then
  echo "Detected flagship pruned BF16 Ref2VA checkpoint: $MODEL_NAME"
else
  echo "NOTE: Exact BF16 Ref2VA filename not found in standard locations. Check the selected Vast variant/model folder in ComfyUI."
fi
echo "NOTE: Restart the template-managed ComfyUI service to load newly installed nodes and model paths; then rerun this connector."
echo "Connection complete. Open the Film Studio using Vast's mapped container port 8501."
