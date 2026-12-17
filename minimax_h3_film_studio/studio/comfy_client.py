from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

import requests


class ComfyError(RuntimeError):
    pass


class ComfyClient:
    def __init__(self, base_url: str, timeout: int = 30):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.client_id = str(uuid.uuid4())

    def health(self) -> dict[str, Any]:
        try:
            r = requests.get(f"{self.base_url}/system_stats", timeout=self.timeout)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            raise ComfyError(f"Cannot reach ComfyUI at {self.base_url}: {e}") from e

    def upload_image(self, path: Path) -> str:
        try:
            with path.open("rb") as f:
                r = requests.post(f"{self.base_url}/upload/image", files={"image": (path.name, f)},
                                  data={"type": "input", "overwrite": "true"}, timeout=120)
            r.raise_for_status()
            body = r.json()
            name = body.get("name", path.name)
            subfolder = body.get("subfolder", "")
            return f"{subfolder}/{name}" if subfolder else name
        except requests.RequestException as e:
            raise ComfyError(f"Image upload failed for {path.name}: {e}") from e

    def upload_reference_file(self, path: Path, input_dir: Path | None = None) -> str:
        """Upload stills through ComfyUI's image endpoint; stage audio/video in its input folder.

        For video/audio references, the native H3 workflow must contain the appropriate
        loader node and the file must be on the ComfyUI host filesystem.
        """
        suffix = path.suffix.lower()
        if suffix in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
            return self.upload_image(path)
        if suffix in {".mp4", ".mov", ".webm", ".wav", ".mp3", ".flac", ".m4a"}:
            if input_dir is None:
                raise ComfyError("For video/audio references, configure the ComfyUI input directory so the Studio can stage the file on the ComfyUI host.")
            input_dir.mkdir(parents=True, exist_ok=True)
            target = input_dir / path.name
            if target.exists():
                target = input_dir / f"{path.stem}_{uuid.uuid4().hex[:6]}{path.suffix}"
            import shutil
            shutil.copy2(path, target)
            return target.name
        raise ComfyError(f"Unsupported reference file type: {suffix}")

    def queue(self, workflow: dict[str, Any]) -> str:
        payload = {"prompt": workflow, "client_id": self.client_id}
        try:
            r = requests.post(f"{self.base_url}/prompt", json=payload, timeout=self.timeout)
            if r.status_code >= 400:
                raise ComfyError(f"ComfyUI rejected workflow ({r.status_code}): {r.text[:2000]}")
            data = r.json()
            if not data.get("prompt_id"):
                raise ComfyError(f"ComfyUI response did not contain prompt_id: {data}")
            return data["prompt_id"]
        except requests.RequestException as e:
            raise ComfyError(f"Could not queue workflow: {e}") from e

    def wait_for_history(self, prompt_id: str, poll_seconds: float = 3, timeout_seconds: int = 7200) -> dict[str, Any]:
        end = time.time() + timeout_seconds
        while time.time() < end:
            try:
                r = requests.get(f"{self.base_url}/history/{prompt_id}", timeout=self.timeout)
                r.raise_for_status()
                data = r.json()
                if prompt_id in data:
                    return data[prompt_id]
            except requests.RequestException:
                pass
            time.sleep(poll_seconds)
        raise TimeoutError(f"Timed out waiting for ComfyUI job {prompt_id}")

    def outputs_from_history(self, history: dict[str, Any]) -> list[dict[str, str]]:
        outputs: list[dict[str, str]] = []
        for node in history.get("outputs", {}).values():
            for key in ("videos", "gifs", "images", "files"):
                values = node.get(key, []) or []
                for item in values:
                    filename = item.get("filename")
                    if filename:
                        outputs.append({"filename": filename,
                                        "subfolder": item.get("subfolder", ""),
                                        "type": item.get("type", "output")})
        return outputs


def load_api_workflow(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        raise ComfyError(f"Could not read workflow JSON: {e}") from e
    # API format is a dict of node IDs -> {class_type, inputs}; a UI workflow
    # includes nodes/links arrays and is not accepted by /prompt.
    if not isinstance(data, dict) or not data:
        raise ComfyError("Workflow JSON is empty or invalid")
    sample = next(iter(data.values()))
    if not isinstance(sample, dict) or "class_type" not in sample or "inputs" not in sample:
        raise ComfyError("This is not ComfyUI API Format JSON. In ComfyUI use Save (API Format), not the regular workflow save.")
    issues = scan_for_non_h3_video_models(data)
    if issues:
        raise ComfyError("The workflow appears to contain a non-MiniMax-H3 video model. This Studio is locked to MiniMax H3 video generation only:\n- " + "\n- ".join(issues))
    return data


def scan_for_non_h3_video_models(workflow: dict[str, Any]) -> list[str]:
    """Best-effort guard against accidentally routing video generation to another model family."""
    banned = ("wan", "ltx", "hunyuanvideo", "cogvideox", "mochi", "stablevideo", "svd", "kling", "seedance")
    issues = []
    for node_id, node in workflow.items():
        cls = str(node.get("class_type", ""))
        cls_lower = cls.lower()
        if any(token in cls_lower for token in banned) and "loadvideo" not in cls_lower:
            issues.append(f"node {node_id}: class_type={cls}")
        for key, value in node.get("inputs", {}).items():
            if not isinstance(value, str):
                continue
            val = value.lower()
            if any(token in val for token in banned) and ("diffusion" in key.lower() or "model" in key.lower() or "checkpoint" in key.lower()):
                issues.append(f"node {node_id}: {key}={value}")
            if any(token in key.lower() for token in ("unet_name", "ckpt_name", "model_name", "checkpoint")):
                if val.endswith((".safetensors", ".gguf", ".ckpt")) and "minimax_h3" not in val and "minimax-h3" not in val:
                    issues.append(f"node {node_id}: {key} references a non-H3 model file ({value})")
    return issues


def inspect_nodes(workflow: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for node_id, node in workflow.items():
        inputs = node.get("inputs", {})
        rows.append({"node_id": str(node_id), "class_type": node.get("class_type", ""),
                     "inputs": ", ".join(inputs.keys())})
    return rows


def make_workflow(workflow_template: dict[str, Any], binding: dict[str, Any], shot: dict[str, Any],
                  project_id: str, upload_map: dict[str, str] | None = None) -> dict[str, Any]:
    """Apply user-mapped prompt, duration, output prefix and reference inputs.

    The user must map these against the current official ComfyUI H3 API workflow.
    Refusing incomplete mappings prevents accidentally rendering template defaults
    or overwriting previous shots.
    """
    workflow = json.loads(json.dumps(workflow_template))
    prompt = shot.get("h3_prompt", "")
    prompt_applied = False
    for item in binding.get("prompt_bindings", []):
        nid, field = str(item.get("node_id", "")), str(item.get("input_name", "text"))
        if nid and nid in workflow and field in workflow[nid].get("inputs", {}):
            if isinstance(workflow[nid]["inputs"][field], list):
                raise ComfyError(f"Prompt binding {nid}.{field} is a connected input, not a text widget. Map an unconnected prompt text input.")
            workflow[nid]["inputs"][field] = prompt
            prompt_applied = True
    if not prompt_applied:
        raise ComfyError("No valid prompt binding is configured. In Render Setup, map the actual H3 positive prompt text input before rendering.")

    fb = binding.get("filename_binding", {})
    nid, field = str(fb.get("node_id", "")), str(fb.get("input_name", "filename_prefix"))
    filename_applied = False
    if nid and nid in workflow and field in workflow[nid].get("inputs", {}):
        if isinstance(workflow[nid]["inputs"][field], list):
            raise ComfyError(f"Filename binding {nid}.{field} is a connected input, not a widget. Map the SaveVideo filename_prefix widget.")
        workflow[nid]["inputs"][field] = f"H3_Film_Studio/{project_id}/{shot['shot_id']}/v{len(shot.get('versions', []))+1:02d}"
        filename_applied = True
    if not filename_applied:
        raise ComfyError("No valid output filename binding is configured. Map the H3 SaveVideo filename_prefix field to keep each shot/version separate.")

    db = binding.get("duration_binding", {})
    dnid, dfield = str(db.get("node_id", "")), str(db.get("input_name", "length"))
    duration_applied = False
    if dnid and dnid in workflow and dfield in workflow[dnid].get("inputs", {}):
        if isinstance(workflow[dnid]["inputs"][dfield], list):
            raise ComfyError(f"Duration binding {dnid}.{dfield} is a connected input, not a numeric widget.")
        mode = db.get("value_mode", "planned_frames")
        workflow[dnid]["inputs"][dfield] = int(shot.get("planned_frames", 245)) if mode == "planned_frames" else float(shot.get("target_seconds", 10))
        duration_applied = True
    if not duration_applied:
        raise ComfyError("No valid duration/frame-count binding is configured. Map the actual H3 latent/frame-count widget so shots use their planned durations.")

    # Apply explicitly mapped LoRA loader widgets. Node IDs and field names are
    # user-mapped from the uploaded API workflow; the Studio never guesses graph topology.
    trigger_terms = []
    for item in binding.get("lora_bindings", []):
        if not item.get("enabled", True):
            continue
        nid = str(item.get("node_id", ""))
        inputs = workflow.get(nid, {}).get("inputs", {}) if nid else {}
        if not inputs:
            raise ComfyError(f"LoRA binding references missing node {nid!r}. Re-map it against the current API workflow.")
        name_field = str(item.get("name_input", "lora_name"))
        strength_field = str(item.get("strength_input", "strength_model"))
        filename = str(item.get("model_file", "")).strip()
        if not filename:
            raise ComfyError(f"LoRA binding for node {nid} has no model_file.")
        if name_field not in inputs or strength_field not in inputs:
            raise ComfyError(f"LoRA node {nid} must expose mapped inputs {name_field!r} and {strength_field!r}.")
        if isinstance(inputs[name_field], list) or isinstance(inputs[strength_field], list):
            raise ComfyError(f"LoRA node {nid} has connected inputs where unconnected widgets were expected.")
        inputs[name_field] = filename
        inputs[strength_field] = float(item.get("strength", 1.0))
        trigger = str(item.get("trigger", "")).strip()
        if trigger:
            trigger_terms.append(trigger)
    if trigger_terms:
        # Trigger terms are appended once, preserving the user's original prompt.
        workflow_prompt = prompt.rstrip() + "\n\nADAPTER TRIGGER TERMS: " + ", ".join(dict.fromkeys(trigger_terms))
        for item in binding.get("prompt_bindings", []):
            nid, field = str(item.get("node_id", "")), str(item.get("input_name", "text"))
            if nid and nid in workflow and field in workflow[nid].get("inputs", {}) and not isinstance(workflow[nid]["inputs"][field], list):
                workflow[nid]["inputs"][field] = workflow_prompt
    upload_map = upload_map or {}
    for ref in binding.get("reference_bindings", []):
        asset_id = str(ref.get("asset_id", ""))
        nid, input_name = str(ref.get("node_id", "")), str(ref.get("input_name", "image"))
        uploaded = upload_map.get(asset_id)
        if uploaded and nid in workflow and input_name in workflow[nid].get("inputs", {}):
            if isinstance(workflow[nid]["inputs"][input_name], list):
                raise ComfyError(f"Reference binding {nid}.{input_name} is a connected input, not a file widget.")
            workflow[nid]["inputs"][input_name] = uploaded
    return workflow
