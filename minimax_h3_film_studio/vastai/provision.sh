#!/usr/bin/env bash
set -Eeuo pipefail
# Attach a specific checked-out version of Studio to Vast's running H3 template.
WORKSPACE="${WORKSPACE:-/workspace}"
REPO_DIR="${H3_REPO_DIR:-$WORKSPACE/min9}"
if [[ ! -d "$REPO_DIR/.git" ]]; then
  if [[ -z "${H3_REPO_REF:-}" ]]; then
    echo 'ERROR: Set H3_REPO_REF to a published branch or tag, or install from a checkout/ZIP and run connect_vast_model.sh directly.' >&2
    exit 1
  fi
  if [[ -e "$REPO_DIR" ]]; then
    echo "ERROR: $REPO_DIR exists but is not a checkout." >&2; exit 1
  fi
  git clone --branch "$H3_REPO_REF" --single-branch https://github.com/nithilanmj-dotcom/min9.git "$REPO_DIR"
else
  echo "Using existing checkout at $REPO_DIR; no automatic pull or checkout will be performed."
  git -C "$REPO_DIR" log -1 --oneline
fi
STUDIO_DIR="$REPO_DIR/minimax_h3_film_studio"
[[ -f "$STUDIO_DIR/vastai/connect_vast_model.sh" ]] || { echo "ERROR: Studio connector missing from checkout." >&2; exit 1; }
bash "$STUDIO_DIR/vastai/connect_vast_model.sh"
