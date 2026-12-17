from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ASSET_TYPES = ["character", "environment", "prop", "style", "voice", "audio", "motion_reference", "other"]
PROJECT_DURATIONS = [1, 2, 5, 10, 20, 30, 45, 60, 90, 120, 150]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def slugify(value: str, fallback: str = "item") -> str:
    value = re.sub(r"[^a-zA-Z0-9_-]+", "_", (value or "").strip()).strip("_")
    return (value or fallback)[:80]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def h3_frame_count(requested_seconds: float, fps: int = 24) -> int:
    """Round duration up to H3's documented 17k+5 frame grid."""
    requested_frames = max(5, math.ceil(float(requested_seconds) * int(fps)))
    k = max(0, math.ceil((requested_frames - 5) / 17))
    frames = 17 * k + 5
    # H3's base trained clip range is roughly 124–362 frames; this planner
    # flags longer requests elsewhere rather than silently splitting them.
    return frames


def h3_actual_seconds(requested_seconds: float, fps: int = 24) -> float:
    return h3_frame_count(requested_seconds, fps) / fps


def shot_id(scene_number: int, shot_number: int) -> str:
    return f"SC{scene_number:03d}_SH{shot_number:03d}"


def build_h3_prompt(shot: dict[str, Any]) -> str:
    """Build only production directions; never generate or rewrite screenplay."""
    fields = [
        ("USER-SUPPLIED SCENE CONTEXT", shot.get("script_excerpt", "")),
        ("VERBATIM EXTRACTS FROM USER-UPLOADED CHARACTER / ENVIRONMENT / STYLE DOCUMENTS", shot.get("asset_context", "")),
        ("USER-SUPPLIED VISUAL STYLE", shot.get("visual_style", "")),
        ("CHARACTER REFERENCES / IDENTITY RULES", shot.get("character_bible", "")),
        ("ENVIRONMENT REFERENCES / LAYOUT RULES", shot.get("environment_bible", "")),
        ("SHOT ACTION AND PERFORMANCE (USER-DIRECTED)", shot.get("action", "")),
        ("CAMERA AND COMPOSITION", shot.get("camera", "")),
        ("LIGHTING AND COLOUR", shot.get("lighting", "")),
        ("CONTINUITY FROM PREVIOUS SHOT", shot.get("continuity_in", "")),
        ("REQUIRED END STATE FOR NEXT SHOT", shot.get("continuity_out", "")),
        ("AUDIO / AMBIENCE / MUSIC DIRECTION", shot.get("audio_direction", "")),
        ("EXACT DIALOGUE — DO NOT PARAPHRASE", shot.get("dialogue", "")),
        ("USER-SUPPLIED EXCLUSIONS", shot.get("negative_constraints", "")),
    ]
    lines = ["Create this shot as part of a consistent animated film using the supplied references."]
    for label, value in fields:
        text = str(value or "").strip()
        if text:
            lines.append(f"\n{label}:\n{text}")
    lines.append("\nPreserve the supplied story context and exact dialogue. Do not add new story events, characters, or dialogue.")
    return "\n".join(lines)


def extract_asset_text(path: Path) -> str:
    """Extract text from supported bible documents without altering source bytes."""
    suffix = path.suffix.lower()
    try:
        if suffix in {".txt", ".md", ".fountain", ".fdx", ".csv"}:
            return path.read_text(encoding="utf-8", errors="replace")
        if suffix == ".docx":
            from docx import Document
            doc = Document(str(path))
            return "\n".join(p.text for p in doc.paragraphs)
        if suffix == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(str(path))
            return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception:
        return ""
    return ""


def collect_asset_context(project_dir: Path, asset_ids: list[str]) -> tuple[str, bool]:
    if not asset_ids:
        return "", False
    index_path = project_dir / "assets.json"
    if not index_path.exists():
        return "", False
    assets = json.loads(index_path.read_text(encoding="utf-8"))["assets"]
    sections = []
    total = 0
    limit = 12000
    truncated = False
    for aid in asset_ids:
        asset = next((a for a in assets if a["asset_id"] == aid), None)
        if not asset or not asset.get("text_content_file"):
            continue
        text_path = project_dir / asset["text_content_file"]
        if not text_path.is_file():
            continue
        content = text_path.read_text(encoding="utf-8", errors="replace").strip()
        if not content:
            continue
        header = f"[{asset.get('asset_type','asset').upper()} BIBLE: {asset.get('label','unnamed')}]\n"
        remaining = limit - total - len(header)
        if remaining <= 0:
            truncated = True
            break
        if len(content) > remaining:
            content = content[:remaining]
            truncated = True
        sections.append(header + content)
        total += len(header) + len(content)
        if truncated:
            break
    return "\n\n".join(sections), truncated


class ProjectStore:
    def __init__(self, root: str | Path):
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def projects(self) -> list[dict[str, Any]]:
        result = []
        for path in sorted(self.root.glob("*/project.json")):
            try:
                result.append(json.loads(path.read_text(encoding="utf-8")))
            except Exception:
                continue
        return result

    def create_project(self, title: str, duration_minutes: float, aspect_ratio: str = "16:9", fps: int = 24,
                       delivery_resolution: str = "1080p") -> Path:
        if not title.strip():
            raise ValueError("Project title is required")
        if duration_minutes <= 0 or duration_minutes > 600:
            raise ValueError("Duration must be >0 and <=600 minutes")
        project_id = f"{slugify(title)}_{uuid.uuid4().hex[:8]}"
        base = self.root / project_id
        for folder in ["script", "assets/character", "assets/environment", "assets/prop", "assets/style",
                       "assets/voice", "assets/audio", "assets/motion_reference", "assets/other", "asset_text",
                       "scenes", "shots", "renders", "approved", "rejected", "exports", "workflows", "logs"]:
            (base / folder).mkdir(parents=True, exist_ok=True)
        project = {
            "project_id": project_id,
            "title": title.strip(),
            "duration_minutes": float(duration_minutes),
            "duration_seconds": float(duration_minutes) * 60,
            "aspect_ratio": aspect_ratio,
            "fps": int(fps),
            "delivery_resolution": delivery_resolution,
            "video_model_lock": "MiniMax H3 only",
            "primary_h3_variant": "Ref2VA",
            "checkpoint_target": "minimax_h3_ref2va_pruned_bf16.safetensors (~40 GB)",
            "script_is_user_owned_read_only": True,
            "script_filename": None,
            "script_sha256": None,
            "created_at": now_iso(),
            "updated_at": now_iso(),
            "commercial_rights_reviewed": False,
        }
        self._write_json(base / "project.json", project)
        self._write_json(base / "assets.json", {"assets": []})
        self._write_json(base / "shots.json", {"shots": []})
        self._write_json(base / "workflow_binding.json", default_binding())
        (base / "README_PROJECT.txt").write_text(
            "User-owned screenplay project. Do not modify the imported screenplay.\n",
            encoding="utf-8")
        return base

    @staticmethod
    def _write_json(path: Path, payload: dict[str, Any]) -> None:
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def get_project(self, project_dir: str | Path) -> dict[str, Any]:
        return json.loads((Path(project_dir) / "project.json").read_text(encoding="utf-8"))

    def save_project(self, project_dir: str | Path, data: dict[str, Any]) -> None:
        data["updated_at"] = now_iso()
        self._write_json(Path(project_dir) / "project.json", data)

    def import_script(self, project_dir: str | Path, filename: str, data: bytes) -> dict[str, Any]:
        """Persist original script bytes unchanged; no text conversion or rewriting."""
        if not data:
            raise ValueError("Script file is empty")
        safe_name = slugify(Path(filename).stem, "screenplay") + Path(filename).suffix.lower()
        path = Path(project_dir) / "script" / safe_name
        if path.exists():
            raise FileExistsError("A script with that name already exists; remove or rename it manually before re-importing.")
        path.write_bytes(data)
        project = self.get_project(project_dir)
        project["script_filename"] = safe_name
        project["script_sha256"] = hashlib.sha256(data).hexdigest()
        self.save_project(project_dir, project)
        return {"filename": safe_name, "sha256": project["script_sha256"], "bytes": len(data)}

    def verify_script_unchanged(self, project_dir: str | Path) -> bool:
        project = self.get_project(project_dir)
        if not project.get("script_filename"):
            return True
        path = Path(project_dir) / "script" / project["script_filename"]
        return path.exists() and sha256_file(path) == project.get("script_sha256")

    def add_asset(self, project_dir: str | Path, filename: str, data: bytes, asset_type: str,
                  label: str, notes: str = "") -> dict[str, Any]:
        if asset_type not in ASSET_TYPES:
            raise ValueError(f"Unsupported asset type: {asset_type}")
        if not data:
            raise ValueError("Asset file is empty")
        base = Path(project_dir)
        safe_name = slugify(Path(filename).stem, "asset") + Path(filename).suffix.lower()
        target = base / "assets" / asset_type / safe_name
        if target.exists():
            stem, suffix = target.stem, target.suffix
            target = target.with_name(f"{stem}_{uuid.uuid4().hex[:6]}{suffix}")
        target.write_bytes(data)
        asset_id = uuid.uuid4().hex[:12]
        extracted = extract_asset_text(target)
        text_content_file = None
        if extracted.strip():
            text_path = base / "asset_text" / f"{asset_id}.txt"
            text_path.write_text(extracted, encoding="utf-8")
            text_content_file = str(text_path.relative_to(base))
        record = {"asset_id": asset_id, "asset_type": asset_type,
                  "label": label.strip() or target.name, "filename": target.name,
                  "relative_path": str(target.relative_to(base)), "notes": notes,
                  "sha256": hashlib.sha256(data).hexdigest(), "uploaded_at": now_iso(),
                  "text_content_file": text_content_file,
                  "text_extracted": bool(extracted.strip())}
        index_path = base / "assets.json"
        index = json.loads(index_path.read_text(encoding="utf-8"))
        index["assets"].append(record)
        self._write_json(index_path, index)
        return record

    def assets(self, project_dir: str | Path) -> list[dict[str, Any]]:
        path = Path(project_dir) / "assets.json"
        return json.loads(path.read_text(encoding="utf-8"))["assets"]

    def add_shot(self, project_dir: str | Path, data: dict[str, Any]) -> dict[str, Any]:
        base = Path(project_dir)
        index_path = base / "shots.json"
        index = json.loads(index_path.read_text(encoding="utf-8"))
        scene_no = int(data.get("scene_number", 1))
        shot_no = int(data.get("shot_number", len(index["shots"]) + 1))
        shot_key = shot_id(scene_no, shot_no)
        if any(s["shot_id"] == shot_key for s in index["shots"]):
            raise ValueError(f"Shot {shot_key} already exists")
        selected_asset_ids = data.get("asset_ids", [])
        asset_context, asset_context_truncated = collect_asset_context(base, selected_asset_ids)
        shot = {
            "shot_id": shot_key,
            "scene_number": scene_no,
            "shot_number": shot_no,
            "title": str(data.get("title") or "").strip(),
            "target_seconds": float(data.get("target_seconds", 10)),
            "script_excerpt": data.get("script_excerpt", ""),
            "visual_style": data.get("visual_style", ""),
            "character_bible": data.get("character_bible", ""),
            "environment_bible": data.get("environment_bible", ""),
            "action": data.get("action", ""),
            "camera": data.get("camera", ""),
            "lighting": data.get("lighting", ""),
            "continuity_in": data.get("continuity_in", ""),
            "continuity_out": data.get("continuity_out", ""),
            "audio_direction": data.get("audio_direction", ""),
            "dialogue": data.get("dialogue", ""),
            "negative_constraints": data.get("negative_constraints", ""),
            "asset_ids": selected_asset_ids,
            "asset_context": asset_context,
            "asset_context_truncated": asset_context_truncated,
            "status": "planned",
            "versions": [],
            "created_at": now_iso(),
        }
        shot["h3_prompt"] = build_h3_prompt(shot)
        shot["planned_frames"] = h3_frame_count(shot["target_seconds"], 24)
        shot["h3_grid_duration_seconds"] = shot["planned_frames"] / 24
        index["shots"].append(shot)
        index["shots"].sort(key=lambda s: (s["scene_number"], s["shot_number"]))
        self._write_json(index_path, index)
        return shot

    def shots(self, project_dir: str | Path) -> list[dict[str, Any]]:
        return json.loads((Path(project_dir) / "shots.json").read_text(encoding="utf-8"))["shots"]

    def update_shot(self, project_dir: str | Path, shot_key: str, updates: dict[str, Any]) -> dict[str, Any]:
        path = Path(project_dir) / "shots.json"
        index = json.loads(path.read_text(encoding="utf-8"))
        for shot in index["shots"]:
            if shot["shot_id"] == shot_key:
                shot.update(updates)
                if "asset_ids" in updates:
                    asset_context, asset_context_truncated = collect_asset_context(Path(project_dir), shot.get("asset_ids", []))
                    shot["asset_context"] = asset_context
                    shot["asset_context_truncated"] = asset_context_truncated
                shot["h3_prompt"] = build_h3_prompt(shot)
                shot["planned_frames"] = h3_frame_count(shot["target_seconds"], 24)
                shot["h3_grid_duration_seconds"] = shot["planned_frames"] / 24
                self._write_json(path, index)
                return shot
        raise KeyError(shot_key)


def default_binding() -> dict[str, Any]:
    # Environment defaults make the same project manager work on Vast.ai and locally.
    return {
        "workflow_file": os.environ.get("H3_COMFYUI_WORKFLOW", ""),
        "comfyui_url": os.environ.get("H3_COMFYUI_URL", "http://127.0.0.1:8188"),
        "comfyui_output_dir": os.environ.get("H3_COMFYUI_OUTPUT_DIR", ""),
        "comfyui_input_dir": os.environ.get("H3_COMFYUI_INPUT_DIR", ""),
        "prompt_bindings": [{"node_id": "", "input_name": "text"}],
        "filename_binding": {"node_id": "", "input_name": "filename_prefix"},
        "duration_binding": {"node_id": "", "input_name": "length", "value_mode": "planned_frames"},
        "reference_bindings": [],
        "lora_bindings": [],
        "notes": "Load the official MiniMax H3 Reference-to-Video workflow in ComfyUI and save it as API Format JSON. Map the actual node IDs after inspection.",
    }
