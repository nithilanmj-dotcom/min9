#!/usr/bin/env bash
set -Eeuo pipefail

# Vast.ai provisioning script for the official ComfyUI template.
# Keeps the Studio source and its data under /workspace (the persistent mount).
WORKSPACE="${WORKSPACE:-/workspace}"
REPO_URL="https://github.com/nithilanmj-dotcom/min9.git"
REPO_DIR="$WORKSPACE/min9"
STUDIO_DIR="$REPO_DIR/minimax_h3_film_studio"

export WORKSPACE
export H3_DATA_ROOT="${H3_DATA_ROOT:-$WORKSPACE/h3_film_studio_data}"
export H3_COMFYUI_PORT="${H3_COMFYUI_PORT:-18188}"
export H3_COMFYUI_URL="http://127.0.0.1:${H3_COMFYUI_PORT}"

if ! command -v git >/dev/null 2>&1; then
  apt-get update
  DEBIAN_FRONTEND=noninteractive apt-get install -y git curl ca-certificates
fi

if [[ -d "$REPO_DIR/.git" ]]; then
  git -C "$REPO_DIR" pull --ff-only
elif [[ -e "$REPO_DIR" ]]; then
  echo "ERROR: $REPO_DIR exists but is not a Git checkout; move it aside before provisioning." >&2
  exit 1
else
  git clone --depth 1 "$REPO_URL" "$REPO_DIR"
fi

if [[ ! -f "$STUDIO_DIR/vastai/connect_vast_model.sh" ]]; then
  echo "ERROR: Film Studio files not found at $STUDIO_DIR" >&2
  exit 1
fi

# Adapt the package defaults to the official template's internal ComfyUI port
# (18188), rather than starting a second server on 8188.
python3 - "$STUDIO_DIR/vastai" <<'PY'
from pathlib import Path
import sys

base = Path(sys.argv[1])


def replace_once_or_keep(text: str, old: str, new: str, label: str) -> str:
    if old in text:
        return text.replace(old, new, 1)
    if new in text:
        return text
    raise SystemExit(f"Could not find expected {label} setting; refusing to patch an unknown script version.")


setup = base / "setup_vastai.sh"
s = setup.read_text(encoding="utf-8")
s = replace_once_or_keep(
    s,
    '"http://127.0.0.1:8188"',
    '"http://127.0.0.1:${H3_COMFYUI_PORT:-18188}"',
    "ComfyUI URL",
)
s = replace_once_or_keep(
    s,
    '"8188"',
    '"${H3_COMFYUI_PORT:-18188}"',
    "ComfyUI port",
)
setup.write_text(s, encoding="utf-8")

connect = base / "connect_vast_model.sh"
s = connect.read_text(encoding="utf-8")
s = replace_once_or_keep(
    s,
    'COMFYUI_PORT="${H3_COMFYUI_PORT:-8188}"',
    'COMFYUI_PORT="${H3_COMFYUI_PORT:-18188}"',
    "connector ComfyUI port",
)
connect.write_text(s, encoding="utf-8")
PY

# Connect to the official template's existing ComfyUI API; do not launch a duplicate.
export COMFYUI_DIR="${COMFYUI_DIR:-}"
export COMFYUI_PYTHON="${COMFYUI_PYTHON:-}"
bash "$STUDIO_DIR/vastai/connect_vast_model.sh"

echo "Film AI Studio provisioning finished."
