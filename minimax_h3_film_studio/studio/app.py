from __future__ import annotations

import json
import csv
import io
import os
import shutil
import time
import subprocess
import sys
from pathlib import Path

import streamlit as st

from studio.assembler import AssemblyError, assemble_film
from studio.comfy_client import ComfyError, ComfyClient, inspect_nodes, load_api_workflow
from studio.core import ASSET_TYPES, PROJECT_DURATIONS, ProjectStore, default_binding
from studio.render_queue import RenderQueue
from studio.script_reader import extract_read_only_preview
from studio.lora_manager import CATALOG as LORA_CATALOG, inventory as lora_inventory

APP_ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = Path(os.environ.get("H3_FILM_STUDIO_DATA", APP_ROOT / "projects")).expanduser().resolve()
STORE = ProjectStore(DATA_ROOT)

st.set_page_config(page_title="MiniMax H3 Film Studio", page_icon="🎬", layout="wide")
st.markdown("""
<style>
.block-container {padding-top: 1.5rem; max-width: 1500px;}
[data-testid="stMetric"] {background: rgba(120,120,120,.08); padding: 14px; border-radius: 12px;}
</style>
""", unsafe_allow_html=True)

st.title("🎬 MiniMax H3 Film Studio")
st.caption("Powered by MiniMax H3 · Local-first production manager · H3 video generation only · Your screenplay stays yours")

projects = STORE.projects()
project_by_id = {p["project_id"]: p for p in projects}

with st.sidebar:
    st.header("Studio")
    st.caption("H3 pruned BF16 target · Ref2VA primary")
    st.caption(f"Project library: {DATA_ROOT}")
    page = st.radio("Workspace", ["Projects", "Assets", "Shot Planner", "Model Library", "Render Setup", "Render Queue", "Film Assembly", "Rights & Diagnostics"])
    st.divider()
    if projects:
        default_project = st.session_state.get("selected_project", projects[-1]["project_id"])
        options = [p["project_id"] for p in projects]
        if default_project not in options:
            default_project = options[-1]
        selected_id = st.selectbox("Active project", options, index=options.index(default_project),
                                   format_func=lambda x: project_by_id[x]["title"])
        st.session_state["selected_project"] = selected_id
        project_dir = DATA_ROOT / selected_id
        project = STORE.get_project(project_dir)
        st.success(f"Active: {project['title']}")
    else:
        selected_id = None
        project_dir = None
        project = None
        st.info("Create a project to begin.")


def require_project() -> bool:
    if project_dir is None:
        st.warning("Create or select a project first.")
        return False
    return True


def load_assets():
    return STORE.assets(project_dir) if project_dir else []


def load_shots():
    return STORE.shots(project_dir) if project_dir else []


if page == "Projects":
    st.header("1 · Create or open a film project")
    st.write("Choose the final film duration. The Studio manages short H3 renders in the background and assembles them into one finished film.")
    with st.form("create_project"):
        title = st.text_input("Project title", placeholder="My animated short film")
        duration_choice = st.selectbox("Film duration", ["1 min", "2 min", "5 min", "10 min", "20 min", "30 min", "45 min", "1 hour", "1.5 hours", "2 hours", "2.5 hours", "Custom"], index=4)
        custom_minutes = st.number_input("Custom duration in minutes", min_value=0.5, max_value=600.0, value=20.0, step=0.5, disabled=duration_choice != "Custom")
        aspect = st.selectbox("Aspect ratio", ["16:9", "2.39:1", "4:3", "1:1", "9:16"], index=0)
        fps = st.selectbox("Frame rate", [24, 30], index=0)
        resolution = st.selectbox("Delivery resolution", ["768p", "1080p", "1440p", "2K"], index=1)
        submitted = st.form_submit_button("Create project", type="primary")
    if submitted:
        duration_map = {"1 min":1,"2 min":2,"5 min":5,"10 min":10,"20 min":20,"30 min":30,"45 min":45,"1 hour":60,"1.5 hours":90,"2 hours":120,"2.5 hours":150}
        minutes = custom_minutes if duration_choice == "Custom" else duration_map[duration_choice]
        new_dir = STORE.create_project(title, minutes, aspect, fps, resolution)
        st.session_state["selected_project"] = new_dir.name
        st.success(f"Created {title}. Select it in the sidebar if it is not active.")
        st.rerun()

    if require_project():
        st.divider()
        st.subheader("Project settings")
        st.json({k: project.get(k) for k in ["project_id", "title", "duration_minutes", "aspect_ratio", "fps", "delivery_resolution", "video_model_lock", "primary_h3_variant", "checkpoint_target"]})
        st.subheader("Your screenplay — import only, never rewritten")
        st.info("The source screenplay is stored unchanged. The Studio has no script-writing or script-rewriting feature.")
        uploaded_script = st.file_uploader("Import your screenplay", type=["txt", "md", "fountain", "fdx", "docx", "pdf"], key="script_upload")
        if uploaded_script and st.button("Store original screenplay unchanged", type="primary"):
            try:
                rec = STORE.import_script(project_dir, uploaded_script.name, uploaded_script.getvalue())
                st.success(f"Stored {rec['filename']} · SHA-256: {rec['sha256']}")
                st.rerun()
            except Exception as e:
                st.error(str(e))
        project = STORE.get_project(project_dir)
        if project.get("script_filename"):
            script_path = project_dir / "script" / project["script_filename"]
            unchanged = STORE.verify_script_unchanged(project_dir)
            st.write(f"Source: `{project['script_filename']}` · Integrity: {'unchanged' if unchanged else 'WARNING: hash mismatch'}")
            if not unchanged:
                st.error("The imported script's fingerprint does not match its stored original. Do not proceed until resolved.")
            with st.expander("Read-only screenplay preview"):
                preview = extract_read_only_preview(script_path)
                st.text_area("Original screenplay preview", preview, height=320, disabled=True)
                st.caption("Display-only extraction. The original uploaded file remains unchanged.")
        else:
            st.warning("No screenplay imported yet.")

elif page == "Assets":
    st.header("2 · Asset library")
    if require_project():
        st.write("Upload the assets you created or have permission to use. Every asset receives a stable ID and checksum.")
        with st.form("asset_upload", clear_on_submit=True):
            asset_type = st.selectbox("Asset category", ASSET_TYPES)
            label = st.text_input("Asset name / character or location ID", placeholder="CHAR-001 Arjun / ENV-001 Railway station")
            notes = st.text_area("Usage notes", placeholder="Front view, blue jacket, keep hair silhouette unchanged…")
            files = st.file_uploader("Select files", accept_multiple_files=True,
                                     type=["png","jpg","jpeg","webp","bmp","mp4","mov","webm","wav","mp3","flac","pdf","docx","txt","md"])
            save_assets = st.form_submit_button("Add assets")
        if save_assets:
            added = 0
            for f in files or []:
                try:
                    STORE.add_asset(project_dir, f.name, f.getvalue(), asset_type, label or Path(f.name).stem, notes)
                    added += 1
                except Exception as e:
                    st.error(f"{f.name}: {e}")
            st.success(f"Added {added} asset(s).")
        assets = load_assets()
        st.metric("Assets in library", len(assets))
        if assets:
            st.dataframe([{k:a.get(k) for k in ["asset_id","asset_type","label","filename","text_extracted","notes"]} for a in assets], use_container_width=True, hide_index=True)
            unextractable = [a["filename"] for a in assets if Path(a["filename"]).suffix.lower() in {".pdf", ".docx", ".txt", ".md"} and not a.get("text_extracted")]
            if unextractable:
                st.warning("Text could not be extracted from: " + ", ".join(unextractable) + ". Scanned PDFs are not OCR-processed; add a text-readable bible or enter the relevant production notes manually.")
        st.caption("The project library can hold many assets. Each H3 request must still respect H3's per-request reference limits; select only the references required for each shot.")

elif page == "Shot Planner":
    st.header("3 · Shot planner")
    if require_project():
        st.warning("You control the screenplay and all creative decisions. This page stores your shot instructions; it does not invent, rewrite, or alter story content.")
        assets = load_assets()
        asset_options = {f"{a['label']} [{a['asset_type']}] · {a['asset_id']}": a['asset_id'] for a in assets}
        with st.expander("Bulk import your own shot directions (CSV)"):
            st.caption("This imports your supplied shot breakdown only. It does not generate or rewrite screenplay content.")
            st.download_button("Download shot CSV template", data=("scene_number,shot_number,title,target_seconds,script_excerpt,visual_style,character_bible,environment_bible,action,camera,lighting,continuity_in,continuity_out,dialogue,audio_direction,negative_constraints\n1,1,Opening shot,10,,,,Describe the action,Wide shot,,,,Exact dialogue here,,No unwanted changes\n"), file_name="h3_shot_manifest_template.csv", mime="text/csv")
            shot_csv = st.file_uploader("Upload completed shot manifest CSV", type=["csv"], key="shot_csv")
            if shot_csv and st.button("Import shots from CSV"):
                try:
                    reader = csv.DictReader(io.StringIO(shot_csv.getvalue().decode("utf-8-sig")))
                    count = 0
                    for row in reader:
                        row["scene_number"] = int(row.get("scene_number") or 1)
                        row["shot_number"] = int(row.get("shot_number") or (count + 1))
                        row["target_seconds"] = float(row.get("target_seconds") or 10)
                        STORE.add_shot(project_dir, row)
                        count += 1
                    st.success(f"Imported {count} user-authored shot rows.")
                    st.rerun()
                except Exception as e:
                    st.error(f"CSV import failed: {e}")
        with st.form("new_shot"):
            c1, c2, c3 = st.columns(3)
            scene_no = c1.number_input("Scene number", min_value=1, value=1, step=1)
            shot_no = c2.number_input("Shot number within scene", min_value=1, value=len([s for s in load_shots() if s['scene_number']==1])+1, step=1)
            target_secs = c3.number_input("Target shot duration (seconds)", min_value=1.0, max_value=15.0, value=10.0, step=0.5)
            st.caption("H3 is trained primarily for approximately 5–15-second clips. Shorter requests are supported by the frame planner but are outside the typical trained range.")
            shot_title = st.text_input("Shot title", placeholder="Arjun enters the platform")
            chosen_assets = st.multiselect("References for this shot", list(asset_options.keys()))
            script_excerpt = st.text_area("Exact script excerpt (optional; paste from your screenplay)", height=90)
            visual_style = st.text_area("Your visual style instruction", placeholder="Hand-drawn 2D anime, line quality, shading, colour palette…")
            character_bible = st.text_area("Character bible instructions", placeholder="CHAR-001 appearance, clothing, proportions, approved reference IDs…")
            environment_bible = st.text_area("Environment bible instructions", placeholder="ENV-001 layout, weather, time of day, fixed objects…")
            action = st.text_area("Character action and performance", placeholder="Describe exactly what happens in this shot…")
            camera = st.text_input("Camera and composition", placeholder="Medium shot, slow push-in, eye-level")
            lighting = st.text_input("Lighting and colour", placeholder="Cool blue evening light")
            continuity_in = st.text_area("Continuity from previous shot", placeholder="Character position, held props, facing direction…")
            continuity_out = st.text_area("Required end-state for next shot", placeholder="Final pose, screen direction, prop state…")
            dialogue = st.text_area("Exact dialogue / voice direction", placeholder="Paste exact dialogue. It will be passed through as supplied.")
            audio = st.text_area("Ambience, sound effects and music direction", placeholder="Rain ambience, distant train sound…")
            negative = st.text_area("Things that must not change / exclusions", placeholder="No costume change, no extra characters, no text in frame…")
            create = st.form_submit_button("Save shot instructions")
        if create:
            try:
                shot = STORE.add_shot(project_dir, {
                    "scene_number": scene_no, "shot_number": shot_no, "target_seconds": target_secs,
                    "title": shot_title, "script_excerpt": script_excerpt, "visual_style": visual_style,
                    "character_bible": character_bible, "environment_bible": environment_bible,
                    "action": action, "camera": camera, "lighting": lighting,
                    "continuity_in": continuity_in, "continuity_out": continuity_out,
                    "dialogue": dialogue, "audio_direction": audio, "negative_constraints": negative,
                    "asset_ids": [asset_options[x] for x in chosen_assets]
                })
                st.success(f"Saved {shot['shot_id']} · H3 frame grid: {shot['planned_frames']} frames ({shot['h3_grid_duration_seconds']:.2f}s)")
                st.rerun()
            except Exception as e:
                st.error(str(e))
        shots = load_shots()
        st.divider()
        st.subheader("Planned shots")
        target = project["duration_seconds"]
        planned = sum(float(s["target_seconds"]) for s in shots)
        m1,m2,m3 = st.columns(3)
        m1.metric("Shots", len(shots))
        m2.metric("Planned runtime", f"{planned/60:.2f} min")
        m3.metric("Target runtime", f"{target/60:.2f} min")
        if shots:
            st.dataframe([{k:s.get(k) for k in ["shot_id","title","target_seconds","status","output_video"]} for s in shots], use_container_width=True, hide_index=True)
            for s in shots:
                with st.expander(f"{s['shot_id']} · {s.get('title') or 'Untitled'} · {s['status']}"):
                    if s.get("asset_context_truncated"):
                        st.warning("Selected bible text was truncated at 12,000 characters for this shot prompt. Split the bible or add only the relevant excerpt to the shot directions.")
                    assets_by_id = {a["asset_id"]: a for a in assets}
                    labels_to_ids = {f"{a['label']} [{a['asset_type']}] · {a['asset_id']}": a["asset_id"] for a in assets}
                    selected_labels = [label for label, aid in labels_to_ids.items() if aid in s.get("asset_ids", [])]
                    with st.form(f"edit_shot_{s['shot_id']}"):
                        edit_title = st.text_input("Shot title", value=s.get("title", ""))
                        edit_duration = st.number_input("Target duration (seconds)", min_value=1.0, max_value=15.0, value=float(s.get("target_seconds", 10)), step=0.5)
                        edit_assets = st.multiselect("Shot reference assets", list(labels_to_ids.keys()), default=selected_labels)
                        edit_script = st.text_area("Exact user screenplay excerpt", value=s.get("script_excerpt", ""), height=70)
                        edit_style = st.text_area("Visual style", value=s.get("visual_style", ""), height=70)
                        edit_char = st.text_area("Character bible / identity instructions", value=s.get("character_bible", ""), height=70)
                        edit_env = st.text_area("Environment bible / layout instructions", value=s.get("environment_bible", ""), height=70)
                        edit_action = st.text_area("Action and performance", value=s.get("action", ""), height=70)
                        edit_camera = st.text_input("Camera", value=s.get("camera", ""))
                        edit_lighting = st.text_input("Lighting", value=s.get("lighting", ""))
                        edit_in = st.text_area("Continuity in", value=s.get("continuity_in", ""), height=60)
                        edit_out = st.text_area("Continuity out", value=s.get("continuity_out", ""), height=60)
                        edit_dialogue = st.text_area("Exact dialogue", value=s.get("dialogue", ""), height=60)
                        edit_audio = st.text_area("Audio direction", value=s.get("audio_direction", ""), height=60)
                        edit_negative = st.text_area("Exclusions / must-not-change", value=s.get("negative_constraints", ""), height=60)
                        save_edit = st.form_submit_button("Save shot directions")
                    if save_edit:
                        updates = {
                            "title": edit_title, "target_seconds": edit_duration,
                            "asset_ids": [labels_to_ids[x] for x in edit_assets],
                            "script_excerpt": edit_script, "visual_style": edit_style,
                            "character_bible": edit_char, "environment_bible": edit_env,
                            "action": edit_action, "camera": edit_camera, "lighting": edit_lighting,
                            "continuity_in": edit_in, "continuity_out": edit_out,
                            "dialogue": edit_dialogue, "audio_direction": edit_audio,
                            "negative_constraints": edit_negative,
                        }
                        changed = any(updates.get(k) != s.get(k) for k in updates)
                        if changed:
                            updates.update({"status": "planned", "output_video": "", "approved_video": ""})
                        STORE.update_shot(project_dir, s["shot_id"], updates)
                        st.success("Shot directions saved. Previous renders are retained in version history; changed shots are marked for a fresh render.")
                        st.rerun()
                    st.text_area("Compiled H3 prompt preview", s.get("h3_prompt", ""), height=180, disabled=True, key=f"prompt_{s['shot_id']}")
                    if s.get("last_error"):
                        st.error(s["last_error"])
                    if s.get("output_video"):
                        st.write(f"Latest render: `{s['output_video']}`")
                    ca, cb, cc = st.columns(3)
                    if ca.button("Approve latest render", key=f"approve_{s['shot_id']}", disabled=not bool(s.get("output_video"))):
                        src = Path(s["output_video"])
                        approved_dir = project_dir / "approved" / s["shot_id"]
                        approved_dir.mkdir(parents=True, exist_ok=True)
                        approved = approved_dir / src.name
                        shutil.copy2(src, approved)
                        STORE.update_shot(project_dir, s["shot_id"], {"status":"approved", "approved_video":str(approved)})
                        st.rerun()
                    if cb.button("Reject latest render", key=f"reject_{s['shot_id']}", disabled=not bool(s.get("output_video"))):
                        STORE.update_shot(project_dir, s["shot_id"], {"status":"rejected"})
                        st.rerun()
                    if cc.button("Queue retake", key=f"retake_{s['shot_id']}", disabled=s.get("status") not in {"rejected", "failed", "rendered", "approved"}):
                        STORE.update_shot(project_dir, s["shot_id"], {"status":"queued", "last_error":""})
                        st.success("Shot queued for another H3 take.")
                        st.rerun()

elif page == "Model Library":
    st.header("3 · MiniMax H3 adapter library")
    st.write("Download the selected third-party assets into the persistent ComfyUI model folders. Model weights are not bundled in this Studio ZIP.")
    inv = lora_inventory()
    st.caption(f"Model root: {os.environ.get('H3_MODEL_ROOT', str(APP_ROOT / 'models'))}")
    for folder, files in inv.items():
        st.write(f"**{folder}** · {len(files)} installed file(s)")
        if files:
            st.code("\n".join(files), language="text")
    st.divider()
    for item in LORA_CATALOG["models"]:
        with st.container(border=True):
            st.subheader(item["name"])
            st.caption(f"Repository: {item['repo_id']} · Target: models/{item['target']}")
            st.write(item.get("notes", ""))
            if item.get("trigger"):
                st.code(f"Trigger: {item['trigger']}")
            if st.button(f"Download / install · {item['name']}", key=f"install_{item['id']}"):
                with st.spinner(f"Downloading {item['name']} from Hugging Face…"):
                    try:
                        result = subprocess.run(
                            [sys.executable, "-m", "studio.lora_manager", "install", "--id", item["id"]],
                            cwd=str(APP_ROOT), capture_output=True, text=True, timeout=7200
                        )
                        if result.returncode == 0:
                            st.success("Installed successfully.")
                            st.code(result.stdout or "Download complete.")
                            st.rerun()
                        else:
                            st.error("Install failed. For gated repositories, accept the Hugging Face terms and run `huggingface-cli login` / set HF_TOKEN.")
                            st.code((result.stderr or result.stdout)[-5000:])
                    except subprocess.TimeoutExpired:
                        st.error("Download timed out. Re-run the install from the Vast terminal; completed files remain in the HF cache.")
    st.warning("Important: installing a weight does not automatically make it active. Add a corresponding existing LoRA loader node to your selected ComfyUI workflow, then map it in Render Setup. Motion Transfer and ControlNet require their own compatible workflow graphs; they are not ordinary drop-in LoRA toggles.")

elif page == "Render Setup":
    st.header("4 · ComfyUI / H3 render setup")
    if require_project():
        st.markdown("Use the official ComfyUI **MiniMax H3 Reference to Video** template. Save it using **Save (API Format)**. Do not use the regular UI workflow JSON.")
        binding_path = project_dir / "workflow_binding.json"
        binding = json.loads(binding_path.read_text(encoding="utf-8"))
        with st.form("comfy_connect"):
            comfy_url = st.text_input("ComfyUI server URL", binding.get("comfyui_url") or os.environ.get("H3_COMFYUI_URL", "http://127.0.0.1:8188"))
            output_dir = st.text_input("ComfyUI output directory (local path)", binding.get("comfyui_output_dir") or os.environ.get("H3_COMFYUI_OUTPUT_DIR", ""))
            input_dir = st.text_input("ComfyUI input directory (needed for video/audio references)", binding.get("comfyui_input_dir") or os.environ.get("H3_COMFYUI_INPUT_DIR", ""))
            workflow_file = st.file_uploader("Upload H3 R2V API-format workflow JSON", type=["json"])
            save_setup = st.form_submit_button("Save connection settings")
        if save_setup:
            binding["comfyui_url"] = comfy_url
            binding["comfyui_output_dir"] = output_dir
            binding["comfyui_input_dir"] = input_dir
            if workflow_file:
                p = project_dir / "workflows" / "h3_r2v_api.json"
                p.write_bytes(workflow_file.getvalue())
                try:
                    load_api_workflow(p)
                    binding["workflow_file"] = str(p)
                    st.success("API-format workflow saved and validated.")
                except ComfyError as e:
                    st.error(str(e))
            binding_path.write_text(json.dumps(binding, indent=2), encoding="utf-8")
            st.rerun()
        workflow_path = Path(binding.get("workflow_file") or "")
        workflow = None
        if workflow_path.is_file():
            try:
                workflow = load_api_workflow(workflow_path)
                st.success(f"Loaded API workflow: {workflow_path.name} · {len(workflow)} nodes")
                st.dataframe(inspect_nodes(workflow), use_container_width=True, hide_index=True)
            except Exception as e:
                st.error(str(e))
        else:
            st.warning("No H3 API workflow configured. Load the official R2V template in ComfyUI, then export API Format JSON and upload it above.")
        if st.button("Test ComfyUI connection"):
            try:
                stats = ComfyClient(binding.get("comfyui_url", "http://127.0.0.1:8188")).health()
                st.success("ComfyUI is reachable.")
                st.json(stats)
            except Exception as e:
                st.error(str(e))
        if workflow:
            node_ids = list(workflow.keys())
            st.subheader("Map actual workflow inputs")
            st.caption("Node IDs vary by ComfyUI template version. Select from the actual API workflow above; no node IDs are guessed.")
            current_prompt = binding.get("prompt_bindings", [{"node_id":"","input_name":"text"}])[0]
            prompt_node = st.selectbox("Prompt node ID", [""] + node_ids, index=(node_ids.index(current_prompt.get("node_id"))+1 if current_prompt.get("node_id") in node_ids else 0))
            prompt_input_options = list(workflow.get(prompt_node, {}).get("inputs", {}).keys()) if prompt_node else ["text"]
            prompt_field = st.selectbox("Prompt input field", prompt_input_options or ["text"])
            filename_node = st.selectbox("Save-video output node ID (optional)", [""] + node_ids, index=(node_ids.index(binding.get("filename_binding", {}).get("node_id"))+1 if binding.get("filename_binding", {}).get("node_id") in node_ids else 0))
            filename_inputs = list(workflow.get(filename_node, {}).get("inputs", {}).keys()) if filename_node else ["filename_prefix"]
            filename_field = st.selectbox("Filename prefix field", filename_inputs or ["filename_prefix"])
            current_duration = binding.get("duration_binding", {"node_id":"", "input_name":"length", "value_mode":"planned_frames"})
            duration_node = st.selectbox("H3 clip-duration / frame-count node ID (optional)", [""] + node_ids, index=(node_ids.index(current_duration.get("node_id"))+1 if current_duration.get("node_id") in node_ids else 0))
            duration_inputs = list(workflow.get(duration_node, {}).get("inputs", {}).keys()) if duration_node else ["length"]
            duration_field = st.selectbox("Duration input field", duration_inputs or ["length"])
            duration_mode = st.radio("Value sent to duration field", ["planned_frames", "target_seconds"], horizontal=True,
                                      index=0 if current_duration.get("value_mode", "planned_frames")=="planned_frames" else 1)
            st.markdown("**Reference asset mappings (JSON)** — map each asset ID to the actual image/video/audio loader node in your H3 workflow.")
            refs_json = st.text_area("Reference bindings", json.dumps(binding.get("reference_bindings", []), indent=2), height=160)
            if st.button("Save workflow mappings", type="primary"):
                try:
                    refs = json.loads(refs_json)
                    if not isinstance(refs, list):
                        raise ValueError("Reference bindings must be a JSON list")
                    binding["prompt_bindings"] = [{"node_id":prompt_node,"input_name":prompt_field}] if prompt_node else []
                    binding["filename_binding"] = {"node_id":filename_node,"input_name":filename_field} if filename_node else {}
                    binding["duration_binding"] = {"node_id":duration_node,"input_name":duration_field,"value_mode":duration_mode} if duration_node else {}
                    binding["reference_bindings"] = refs
                    binding_path.write_text(json.dumps(binding, indent=2), encoding="utf-8")
                    st.success("Workflow bindings saved.")
                except Exception as e:
                    st.error(f"Could not save bindings: {e}")
        st.subheader("Adapter / LoRA mappings")
        st.caption("Add one mapping per existing ComfyUI LoRA loader node. The Studio edits only the named node widgets; it does not invent or rewire graph connections. For standard ComfyUI LoraLoaderModelOnly nodes, use lora_name and strength_model.")
        lora_json = st.text_area("LoRA bindings (JSON)", json.dumps(binding.get("lora_bindings", []), indent=2), height=180,
                                 help='Example: [{"enabled":true,"node_id":"42","name_input":"lora_name","strength_input":"strength_model","model_file":"3D-Animation-Style.safetensors","strength":0.4,"trigger":"3dsrx"}]')
        if st.button("Save adapter mappings"):
            try:
                parsed = json.loads(lora_json)
                if not isinstance(parsed, list):
                    raise ValueError("LoRA bindings must be a JSON list.")
                for item in parsed:
                    if not isinstance(item, dict):
                        raise ValueError("Each LoRA binding must be a JSON object.")
                    if item.get("enabled", True) and not item.get("node_id"):
                        raise ValueError("Every enabled LoRA mapping needs a real node_id.")
                binding["lora_bindings"] = parsed
                binding_path.write_text(json.dumps(binding, indent=2), encoding="utf-8")
                st.success("Adapter mappings saved.")
                st.rerun()
            except Exception as e:
                st.error(f"Could not save adapter mappings: {e}")

        st.info("This app sends jobs to ComfyUI; ComfyUI must already have the official H3 models and working H3 workflow installed. Test one shot first. Still images are uploaded by API; local video/audio reference files are staged in the configured ComfyUI input directory and must be mapped to the correct loader nodes.")

elif page == "Render Queue":
    st.header("5 · H3 render queue")
    if require_project():
        shots = load_shots()
        binding = json.loads((project_dir / "workflow_binding.json").read_text(encoding="utf-8"))
        queued = [s for s in shots if s["status"] == "queued"]
        planned = [s for s in shots if s["status"] == "planned"]
        failed = [s for s in shots if s["status"] == "failed"]
        c1,c2,c3 = st.columns(3)
        c1.metric("Planned", len(planned))
        c2.metric("Queued", len(queued))
        c3.metric("Failed", len(failed))
        ca,cb = st.columns(2)
        if ca.button("Queue all planned shots", type="primary", disabled=not planned):
            q = RenderQueue(project_dir).enqueue_all_planned()
            st.success(f"Queued {q} shots.")
            st.rerun()
        if cb.button("Refresh status"):
            st.rerun()
        if st.button("Queue failed and rejected shots for retake", disabled=not any(s["status"] in {"failed", "rejected"} for s in shots)):
            q = RenderQueue(project_dir).queue_retry_items()
            st.success(f"Queued {q} retry shots.")
            st.rerun()
        workflow_path = Path(binding.get("workflow_file") or "")
        script_ok = bool(project.get("script_filename")) and STORE.verify_script_unchanged(project_dir)
        if not script_ok:
            st.warning("Import your original screenplay and verify its SHA-256 integrity before rendering. The Studio will not edit it.")
        if st.button("Start sequential H3 render queue", type="primary", disabled=not (script_ok and workflow_path.is_file() and bool(binding.get("comfyui_output_dir")) and (queued or planned))):
            if planned:
                q = RenderQueue(project_dir).enqueue_all_planned()
                st.info(f"Queued {q} planned shots.")
            queue = RenderQueue(project_dir)
            queue.start(binding.get("comfyui_url", "http://127.0.0.1:8188"), workflow_path, binding,
                        Path(binding.get("comfyui_output_dir") or ""))
            st.success("Render worker started. Use Refresh status to check progress.")
        if shots:
            st.dataframe([{k:s.get(k) for k in ["shot_id","title","status","comfy_prompt_id","output_video","last_error"]} for s in shots], use_container_width=True, hide_index=True)
        if not binding.get("comfyui_output_dir"):
            st.warning("Set the exact ComfyUI output directory in Render Setup before starting the queue.")
        st.caption("Keep this Studio process running while the queue operates. ComfyUI performs model inference; the Studio only manages jobs and files.")

elif page == "Film Assembly":
    st.header("6 · Automatic film assembly")
    if require_project():
        shots = load_shots()
        approved = [s for s in shots if s.get("status") == "approved" and s.get("approved_video")]
        approved.sort(key=lambda s: (s["scene_number"], s["shot_number"]))
        target_seconds = project["duration_seconds"]
        approved_seconds = sum(float(s["target_seconds"]) for s in approved)
        st.metric("Approved shots", len(approved))
        st.metric("Approved timeline duration", f"{approved_seconds/60:.2f} min")
        st.metric("Project target", f"{target_seconds/60:.2f} min")
        if not approved:
            st.warning("No approved shots yet. Render and approve shots in the Shot Planner page.")
        else:
            ratio_dims = {"16:9":(1920,1080),"2.39:1":(1920,804),"4:3":(1440,1080),"1:1":(1080,1080),"9:16":(1080,1920)}
            res = project.get("delivery_resolution", "1080p")
            if res == "768p":
                w,h = ratio_dims[project["aspect_ratio"]]
                scale = 0.711
                w,h = int(w*scale)//2*2, int(h*scale)//2*2
            elif res == "1440p":
                w,h = ratio_dims[project["aspect_ratio"]]
                scale = 1.333
                w,h = int(w*scale)//2*2, int(h*scale)//2*2
            elif res == "2K":
                w,h = ratio_dims[project["aspect_ratio"]]
                scale = 1.333
                w,h = int(w*scale)//2*2, int(h*scale)//2*2
            else:
                w,h = ratio_dims[project["aspect_ratio"]]
            st.write(f"Output canvas: **{w} × {h} · {project['fps']} FPS**")
            if abs(approved_seconds-target_seconds) > 2:
                st.warning(f"Approved shots total {approved_seconds:.1f}s, while the project target is {target_seconds:.1f}s. The assembly preserves your approved shot timings; add or adjust your shot durations before final export if you need the exact target runtime.")
            output_name = st.text_input("Final file name", f"{project['title']}_FINAL.mp4")
            if st.button("Assemble one complete MP4", type="primary"):
                try:
                    safe_name = Path(output_name).name.strip() or f"{project['title']}_FINAL.mp4"
                    if not safe_name.lower().endswith(".mp4"):
                        safe_name += ".mp4"
                    out = project_dir / "exports" / safe_name
                    paths = [s["approved_video"] for s in approved]
                    durations = [float(s["target_seconds"]) for s in approved]
                    result = assemble_film(paths, out, w, h, int(project["fps"]), durations=durations)
                    st.success(f"Film assembled: {result}")
                    st.video(str(result))
                except Exception as e:
                    st.error(str(e))

elif page == "Rights & Diagnostics":
    st.header("7 · Commercial rights and system checks")
    st.warning("This software's MIT licence does not grant a licence to MiniMax H3 weights or any third-party assets. Review MiniMax's current community licence and your festival territories before commercial release.")
    st.markdown("- MiniMax H3 model name must be shown in the product interface where required by its licence.\n- India is within the stated community-licence territory; the US, UK, EU and South Korea are excluded.\n- If annual revenue from your commercial product/service using H3 exceeds US$20 million, prior written MiniMax authorisation is required.\n- The community licence restricts use/display of H3 outputs outside its applicable territory. International festival screenings therefore need a venue/territory rights check.\n- Keep permissions for screenplay, character artwork, voices, music, motion footage and other uploaded assets.")
    st.markdown("Official references: [MiniMax H3 model](https://huggingface.co/MiniMaxAI/MiniMax-H3) · [H3 licence](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE) · [ComfyUI H3 guide](https://docs.comfy.org/tutorials/video/minimax/minimax-h3)")
    if require_project():
        project["commercial_rights_reviewed"] = st.checkbox("I have reviewed MiniMax H3 licence, distribution territories, user asset rights and festival requirements.", value=project.get("commercial_rights_reviewed", False))
        if st.button("Save rights review status"):
            STORE.save_project(project_dir, project)
            st.success("Rights review status saved.")
        st.divider()
        st.subheader("Local diagnostics")
        st.write(f"Screenplay SHA-256 unchanged: **{STORE.verify_script_unchanged(project_dir)}**")
        st.write(f"Assets: **{len(load_assets())}** · Shots: **{len(load_shots())}**")
        st.write(f"Project directory: `{project_dir}`")
        with st.expander("Project JSON"):
            st.json(project)
