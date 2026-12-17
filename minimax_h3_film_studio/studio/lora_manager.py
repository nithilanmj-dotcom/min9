from __future__ import annotations
import argparse, json, os, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = json.loads((Path(__file__).with_name("lora_catalog.json")).read_text(encoding="utf-8"))
MODEL_ROOT = Path(os.environ.get("H3_MODEL_ROOT", ROOT / "models")).expanduser()

def install(model_id: str, force: bool = False) -> list[Path]:
    item = next((x for x in CATALOG["models"] if x["id"] == model_id), None)
    if not item:
        raise ValueError(f"Unknown model id: {model_id}")
    try:
        from huggingface_hub import snapshot_download
    except ImportError as exc:
        raise RuntimeError("Install requirements first: python -m pip install -r requirements.txt (huggingface_hub is required).") from exc
    target_dir = MODEL_ROOT / item["target"]
    target_dir.mkdir(parents=True, exist_ok=True)
    # Download only explicitly catalogued files/patterns; never clone entire model repos.
    cache = snapshot_download(
        repo_id=item["repo_id"],
        allow_patterns=item["patterns"],
        token=os.environ.get("HF_TOKEN") or None,
    )
    cache_path = Path(cache)
    installed = []
    for pattern in item["patterns"]:
        if pattern.startswith("*."):
            matches = list(cache_path.rglob(pattern))
        else:
            candidate = cache_path / pattern
            matches = [candidate] if candidate.is_file() else []
        for src in matches:
            if not src.is_file():
                continue
            if item["id"] == "motion_transfer":
                if src.suffix.lower() == ".json":
                    dest_dir = ROOT / "workflow_library" / "motion_transfer"
                elif src.suffix.lower() in {".md", ".txt"}:
                    dest_dir = ROOT / "docs" / "adapters"
                else:
                    dest_dir = MODEL_ROOT / "loras"
            else:
                dest_dir = target_dir
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / src.name
            if dest.exists() and not force:
                installed.append(dest)
                continue
            if dest.exists() and force:
                dest.unlink()
            shutil.copy2(src, dest)
            installed.append(dest)
    if not installed:
        raise RuntimeError(f"No files were downloaded for {model_id}. Check repository file names, access permissions and HF authentication.")
    return installed

def inventory():
    result = {}
    for folder in ("loras", "model_patches"):
        path = MODEL_ROOT / folder
        result[folder] = sorted(str(p.relative_to(MODEL_ROOT)) for p in path.rglob("*.safetensors")) if path.exists() else []
    return result

def main():
    ap = argparse.ArgumentParser(description="Install verified MiniMax H3 Film Studio adapter assets.")
    ap.add_argument("action", choices=["list", "install"])
    ap.add_argument("--id", dest="model_id")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    if args.action == "list":
        print(json.dumps({"model_root": str(MODEL_ROOT), "inventory": inventory(), "catalog": CATALOG}, indent=2))
        return
    if not args.model_id:
        ap.error("--id is required for install")
    for path in install(args.model_id, args.force):
        print(f"INSTALLED {path}")
if __name__ == "__main__":
    main()
