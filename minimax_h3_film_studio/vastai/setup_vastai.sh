#!/usr/bin/env bash
set -Eeuo pipefail

# One-time/idempotent Vast.ai installer for MiniMax H3 Film Studio.
# Intended for Vast SSH/Jupyter PyTorch or ComfyUI containers.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STUDIO_HOME="$(cd "$SCRIPT_DIR/.." && pwd)"
WORKSPACE="${WORKSPACE:-/workspace}"
PYTHON_BIN="${PYTHON_BIN:-}"
if [[ -z "$PYTHON_BIN" ]]; then PYTHON_BIN="$(command -v python3 || true)"; fi
if [[ -z "$PYTHON_BIN" ]]; then PYTHON_BIN="$(command -v python || true)"; fi

if [[ -z "${H3_DATA_ROOT:-}" ]]; then
  if command -v mountpoint >/dev/null 2>&1 && mountpoint -q /data; then
    H3_DATA_ROOT="/data/h3_film_studio"
  else
    H3_DATA_ROOT="$WORKSPACE/h3_film_studio_data"
    echo "WARNING: no Vast volume detected at /data; data will be on the instance disk. Attach a Vast volume mounted at /data for persistence."
  fi
fi

mkdir -p "$H3_DATA_ROOT"/{projects,models/diffusion_models,models/text_encoders,models/vae,models/loras,models/model_patches,models/embeddings,comfyui_input,comfyui_output,logs,runtime}

# System packages required for video assembly and Git-based ComfyUI setup.
NEED_SYSTEM_PACKAGES=0
command -v ffmpeg >/dev/null 2>&1 || NEED_SYSTEM_PACKAGES=1
command -v git >/dev/null 2>&1 || NEED_SYSTEM_PACKAGES=1
if command -v python3 >/dev/null 2>&1 && ! python3 -m venv --help >/dev/null 2>&1; then NEED_SYSTEM_PACKAGES=1; fi
if [[ "$NEED_SYSTEM_PACKAGES" == "1" ]]; then
  if command -v apt-get >/dev/null 2>&1; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update
    apt-get install -y --no-install-recommends ffmpeg git curl ca-certificates python3-venv python3-dev build-essential
    rm -rf /var/lib/apt/lists/*
  else
    echo "ERROR: ffmpeg/git/python3-venv missing and apt-get is unavailable. Install them in this image first." >&2
    exit 1
  fi
fi

if [[ -z "$PYTHON_BIN" ]]; then
  echo "ERROR: python3 was not found." >&2
  exit 1
fi
"$PYTHON_BIN" - <<'PY'
import sys
if sys.version_info < (3, 10):
    raise SystemExit(f"Python 3.10+ required; found {sys.version.split()[0]}")
print("Python:", sys.version.split()[0])
PY

# Locate an existing ComfyUI install first. If none exists, clone the official repo.
COMFYUI_DIR="${COMFYUI_DIR:-}"
if [[ -n "$COMFYUI_DIR" && ! -f "$COMFYUI_DIR/main.py" ]]; then
  echo "ERROR: COMFYUI_DIR=$COMFYUI_DIR does not contain main.py" >&2
  exit 1
fi
if [[ -z "$COMFYUI_DIR" ]]; then
  for candidate in "$WORKSPACE/ComfyUI" "$WORKSPACE/comfyui" /root/ComfyUI /opt/ComfyUI /app/ComfyUI; do
    if [[ -f "$candidate/main.py" ]]; then COMFYUI_DIR="$candidate"; break; fi
  done
fi
if [[ -z "$COMFYUI_DIR" ]]; then
  # Keep a newly cloned ComfyUI tree on the attached volume when available.
  if command -v mountpoint >/dev/null 2>&1 && mountpoint -q /data; then
    COMFYUI_DIR="$H3_DATA_ROOT/ComfyUI"
  else
    COMFYUI_DIR="$WORKSPACE/ComfyUI"
  fi
  mkdir -p "$(dirname "$COMFYUI_DIR")"
  echo "No ComfyUI installation found. Cloning the official ComfyUI repository to $COMFYUI_DIR"
  git clone https://github.com/Comfy-Org/ComfyUI.git "$COMFYUI_DIR"
  COMFYUI_INSTALL_REQUIREMENTS=1
else
  COMFYUI_INSTALL_REQUIREMENTS="${INSTALL_COMFYUI_REQUIREMENTS:-0}"
  if [[ "${UPDATE_COMFYUI:-0}" == "1" ]]; then
    git -C "$COMFYUI_DIR" pull --ff-only
    COMFYUI_INSTALL_REQUIREMENTS=1
  fi
fi

# Use the existing ComfyUI venv when present; otherwise use the container Python.
if [[ -n "${COMFYUI_PYTHON:-}" ]]; then
  :
elif [[ -x "$COMFYUI_DIR/.venv/bin/python" ]]; then
  COMFYUI_PYTHON="$COMFYUI_DIR/.venv/bin/python"
elif [[ -x "$COMFYUI_DIR/venv/bin/python" ]]; then
  COMFYUI_PYTHON="$COMFYUI_DIR/venv/bin/python"
else
  COMFYUI_PYTHON="$PYTHON_BIN"
fi

if [[ "${COMFYUI_INSTALL_REQUIREMENTS:-0}" == "1" ]]; then
  echo "Installing ComfyUI Python requirements using $COMFYUI_PYTHON"
  "$COMFYUI_PYTHON" -m pip install --upgrade pip
  "$COMFYUI_PYTHON" -m pip install -r "$COMFYUI_DIR/requirements.txt"
fi

# Require a CUDA-enabled PyTorch environment; do not silently replace its Torch build.
"$COMFYUI_PYTHON" - <<'PY'
try:
    import torch
except Exception as exc:
    raise SystemExit("PyTorch is missing from the selected ComfyUI Python. Use a CUDA/PyTorch Vast template or set COMFYUI_PYTHON to the ComfyUI environment. Details: " + str(exc))
print("PyTorch:", torch.__version__)
print("CUDA available:", torch.cuda.is_available())
if not torch.cuda.is_available():
    raise SystemExit("CUDA is not available to this container. Check the Vast GPU allocation and NVIDIA driver/runtime.")
print("GPU:", torch.cuda.get_device_name(0))
PY

# Persistent extra model directory. ComfyUI reads extra_model_paths.yaml at startup.
EXTRA_PATHS="$COMFYUI_DIR/extra_model_paths.yaml"
if [[ ! -f "$EXTRA_PATHS" ]]; then
  cat > "$EXTRA_PATHS" <<EOF
# MiniMax H3 Film Studio persistent model storage (managed by setup_vastai.sh)
h3_film_studio:
  base_path: $H3_DATA_ROOT/models
  diffusion_models: diffusion_models/
  text_encoders: text_encoders/
  vae: vae/
  loras: loras/
  model_patches: model_patches/
  embeddings: embeddings/
EOF
else
  if ! grep -q '^h3_film_studio:' "$EXTRA_PATHS"; then
    cp "$EXTRA_PATHS" "$EXTRA_PATHS.bak.$(date +%Y%m%d%H%M%S)"
    cat >> "$EXTRA_PATHS" <<EOF

# MiniMax H3 Film Studio persistent model storage (managed by setup_vastai.sh)
h3_film_studio:
  base_path: $H3_DATA_ROOT/models
  diffusion_models: diffusion_models/
  text_encoders: text_encoders/
  vae: vae/
  loras: loras/
  model_patches: model_patches/
  embeddings: embeddings/
EOF
  fi
fi

# Upgrade older persistent path blocks that already existed before model_patches
# was introduced, without rewriting the user's YAML or creating duplicate keys.
if ! grep -q '^h3_film_studio_patch_models:' "$EXTRA_PATHS"; then
    cat >> "$EXTRA_PATHS" <<EOF

# MiniMax H3 ControlNet model patches (managed by setup_vastai.sh)
h3_film_studio_patch_models:
  base_path: $H3_DATA_ROOT/models
  model_patches: model_patches/
EOF
fi

# Install the Studio-specific nodes without altering ComfyUI's Torch/CUDA packages.
CUSTOM_NODE_DEST="$COMFYUI_DIR/custom_nodes/ComfyUI-H3-Film-Studio"
mkdir -p "$COMFYUI_DIR/custom_nodes"
rm -rf "$CUSTOM_NODE_DEST"
cp -a "$STUDIO_HOME/comfyui_custom_nodes/ComfyUI-H3-Film-Studio" "$CUSTOM_NODE_DEST"

# Install the Studio into a separate venv that can see the container's preinstalled PyTorch.
STUDIO_VENV="$H3_DATA_ROOT/runtime/studio-venv"
if [[ ! -x "$STUDIO_VENV/bin/python" ]]; then
  "$PYTHON_BIN" -m venv --system-site-packages "$STUDIO_VENV"
fi
"$STUDIO_VENV/bin/python" -m pip install --upgrade pip wheel
"$STUDIO_VENV/bin/python" -m pip install -r "$STUDIO_HOME/requirements.txt"

# Persist configuration for every service start.
RUNTIME_ENV="$H3_DATA_ROOT/runtime/runtime.env"
{
  printf 'export H3_STUDIO_HOME=%q\n' "$STUDIO_HOME"
  printf 'export H3_DATA_ROOT=%q\n' "$H3_DATA_ROOT"
  printf 'export H3_FILM_STUDIO_DATA=%q\n' "$H3_DATA_ROOT/projects"
  printf 'export H3_MODEL_ROOT=%q\n' "$H3_DATA_ROOT/models"
  printf 'export COMFYUI_DIR=%q\n' "$COMFYUI_DIR"
  printf 'export COMFYUI_PYTHON=%q\n' "$COMFYUI_PYTHON"
  printf 'export H3_COMFYUI_URL=%q\n' "${H3_COMFYUI_URL:-http://127.0.0.1:${H3_COMFYUI_PORT:-8188}}"
  printf 'export H3_COMFYUI_OUTPUT_DIR=%q\n' "${H3_COMFYUI_OUTPUT_DIR:-$H3_DATA_ROOT/comfyui_output}"
  printf 'export H3_COMFYUI_INPUT_DIR=%q\n' "${H3_COMFYUI_INPUT_DIR:-$H3_DATA_ROOT/comfyui_input}"
  printf 'export STREAMLIT_SERVER_ADDRESS=%q\n' "0.0.0.0"
  printf 'export STREAMLIT_SERVER_PORT=%q\n' "${H3_STUDIO_PORT:-8501}"
  printf 'export H3_COMFYUI_PORT=%q\n' "${H3_COMFYUI_PORT:-8188}"
  printf 'export H3_STUDIO_PORT=%q\n' "${H3_STUDIO_PORT:-8501}"
  printf 'export H3_REQUIRE_EXISTING_COMFYUI=%q\n' "${H3_REQUIRE_EXISTING_COMFYUI:-0}"
} > "$RUNTIME_ENV"
chmod 600 "$RUNTIME_ENV"

# Write a marker only after every setup action succeeded.
touch "$H3_DATA_ROOT/runtime/setup_complete"

cat <<EOF

SETUP COMPLETE
--------------
Studio folder: $STUDIO_HOME
ComfyUI folder: $COMFYUI_DIR
Persistent data: $H3_DATA_ROOT
Persistent H3 model folders: $H3_DATA_ROOT/models/{diffusion_models,text_encoders,vae,loras,embeddings}

Next: run
  bash "$STUDIO_HOME/vastai/start_services.sh"

Vast.ai template must expose container TCP ports 8188 (ComfyUI) and 8501 (Studio).
Before rendering, put the H3 checkpoints/encoder/VAEs in the persistent model folders and confirm the BF16 Ref2VA workflow loads.
EOF
