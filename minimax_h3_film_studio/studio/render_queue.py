from __future__ import annotations

import json
import threading
import time
import traceback
from pathlib import Path
from typing import Any

from .comfy_client import ComfyClient, load_api_workflow, make_workflow


class RenderQueue:
    """Sequential local render coordinator; ComfyUI handles H3 inference."""
    def __init__(self, project_dir: Path, state_callback=None):
        self.project_dir = Path(project_dir)
        self.state_callback = state_callback or (lambda: None)
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    def _read(self, name: str) -> dict[str, Any]:
        return json.loads((self.project_dir / name).read_text(encoding="utf-8"))

    def _write(self, name: str, data: dict[str, Any]) -> None:
        (self.project_dir / name).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def enqueue_all_planned(self) -> int:
        index = self._read("shots.json")
        count = 0
        for shot in index["shots"]:
            if shot["status"] == "planned":
                shot["status"] = "queued"
                count += 1
        self._write("shots.json", index)
        return count

    def queue_retry_items(self) -> int:
        index = self._read("shots.json")
        count = 0
        for shot in index["shots"]:
            if shot["status"] in {"failed", "rejected"}:
                shot["status"] = "queued"
                shot["last_error"] = ""
                count += 1
        self._write("shots.json", index)
        return count

    def start(self, comfy_url: str, workflow_path: Path, binding: dict[str, Any], output_dir: Path,
              only_status: tuple[str, ...] = ("queued",)) -> None:
        if self._thread and self._thread.is_alive():
            raise RuntimeError("Render queue is already running")
        self._stop.clear()
        self._thread = threading.Thread(target=self._run,
            args=(comfy_url, workflow_path, binding, output_dir, only_status), daemon=True)
        self._thread.start()

    def stop_after_current(self) -> None:
        self._stop.set()

    def _run(self, comfy_url: str, workflow_path: Path, binding: dict[str, Any],
             output_dir: Path, only_status: tuple[str, ...]) -> None:
        client = ComfyClient(comfy_url)
        try:
            workflow_template = load_api_workflow(workflow_path)
            while not self._stop.is_set():
                index = self._read("shots.json")
                target = next((s for s in index["shots"] if s["status"] in only_status), None)
                if not target:
                    break
                shot_id = target["shot_id"]
                self._set_shot(shot_id, status="rendering", last_error="")
                try:
                    upload_map = self._upload_references(client, target, binding)
                    workflow = make_workflow(workflow_template, binding, target,
                                             self.project_dir.name, upload_map)
                    prompt_id = client.queue(workflow)
                    self._set_shot(shot_id, comfy_prompt_id=prompt_id)
                    hist = client.wait_for_history(prompt_id)
                    outputs = client.outputs_from_history(hist)
                    candidates = []
                    base = Path(binding.get("comfyui_output_dir") or output_dir)
                    for item in outputs:
                        fp = base / item.get("subfolder", "") / item["filename"]
                        if fp.is_file():
                            candidates.append(fp)
                    # Some custom video nodes omit a standard history key. Search
                    # the configured ComfyUI output folder for the generated prefix.
                    if not candidates:
                        prefix = f"H3_Film_Studio/{self.project_dir.name}/{shot_id}"
                        candidates = list(base.glob(f"**/{shot_id}*.mp4"))
                    if not candidates:
                        raise RuntimeError("ComfyUI job finished, but no output video was found. Check SaveVideo output node and the configured ComfyUI output directory.")
                    selected = candidates[-1]
                    dest_dir = self.project_dir / "renders" / shot_id
                    dest_dir.mkdir(parents=True, exist_ok=True)
                    version = len(target.get("versions", [])) + 1
                    dest = dest_dir / f"v{version:02d}_{selected.name}"
                    if selected.resolve() != dest.resolve():
                        import shutil
                        shutil.copy2(selected, dest)
                    version_record = {"version": version, "path": str(dest), "prompt_id": prompt_id,
                                      "created_at": time.time(), "approved": False}
                    self._set_shot(shot_id, status="rendered", versions_append=version_record,
                                   output_video=str(dest), last_error="")
                except Exception as e:
                    self._set_shot(shot_id, status="failed", last_error=f"{e}\n{traceback.format_exc(limit=4)}")
                self.state_callback()
        finally:
            self.state_callback()

    def _upload_references(self, client: ComfyClient, shot: dict[str, Any], binding: dict[str, Any]) -> dict[str, str]:
        assets_index = self._read("assets.json")["assets"]
        selected = set(shot.get("asset_ids", []))
        mapping = {}
        input_dir_text = binding.get("comfyui_input_dir", "")
        input_dir = Path(input_dir_text).expanduser() if input_dir_text else None
        counts = {"image": 0, "video": 0, "audio": 0}
        seen_asset_ids: set[str] = set()
        for ref in binding.get("reference_bindings", []):
            asset_id = str(ref.get("asset_id", ""))
            if asset_id and asset_id in selected:
                asset = next((a for a in assets_index if a["asset_id"] == asset_id), None)
                if asset:
                    path = self.project_dir / asset["relative_path"]
                    suffix = path.suffix.lower()
                    kind = "image" if suffix in {".png", ".jpg", ".jpeg", ".webp", ".bmp"} else ("video" if suffix in {".mp4", ".mov", ".webm"} else ("audio" if suffix in {".wav", ".mp3", ".flac", ".m4a"} else "other"))
                    if kind == "other":
                        raise RuntimeError(f"Reference asset {path.name} is not an H3 image, video, or audio reference")
                    if asset_id not in seen_asset_ids:
                        counts[kind] += 1
                        seen_asset_ids.add(asset_id)
                        if counts[kind] > {"image": 9, "video": 3, "audio": 3}[kind]:
                            raise RuntimeError("H3 per-type reference limit exceeded: maximum 9 images, 3 videos, and 3 audio references")
                        if sum(counts.values()) > 12:
                            raise RuntimeError("H3 mixed-reference limit exceeded: no more than 12 reference files in one request")
                        # The public H3 reference interface limits combined reference-video duration.
                        if kind == "video":
                            ffprobe = shutil.which("ffprobe")
                            if ffprobe:
                                probe = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)], capture_output=True, text=True)
                                if probe.returncode == 0 and probe.stdout.strip():
                                    try:
                                        video_seconds = float(probe.stdout.strip())
                                        prior_video_seconds = float(shot.get("reference_video_seconds", 0.0))
                                        shot["reference_video_seconds"] = prior_video_seconds + video_seconds
                                        if video_seconds < 2 or shot["reference_video_seconds"] > 15.0:
                                            raise RuntimeError("H3 reference videos must be at least 2 seconds each and no more than 15 seconds combined for one request")
                                    except ValueError:
                                        pass
                    mapping[asset_id] = client.upload_reference_file(path, input_dir=input_dir)
        return mapping

    def _set_shot(self, key: str, **updates) -> None:
        path = self.project_dir / "shots.json"
        index = json.loads(path.read_text(encoding="utf-8"))
        for shot in index["shots"]:
            if shot["shot_id"] == key:
                append = updates.pop("versions_append", None)
                shot.update(updates)
                if append:
                    shot.setdefault("versions", []).append(append)
                break
        path.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
        self.state_callback()
