# Attach Film Studio to the Vast MiniMax H3 template

This integration is intended for the Vast **MiniMax H3 ComfyUI** model template. It has offline tests, but has not been validated on a real Vast GPU instance. Template layouts, internal ports and workflow node IDs can change. A successful local test or a loaded model catalog does not prove GPU inference or adapter compatibility.

## 1. Start the template

- Choose the MiniMax H3 template and a suitable GPU. Vast currently recommends the RTX PRO 6000 Server. Check the live rental price and availability. Allow sufficient disk space for the preinstalled models and any additional adapters and renders.
- Use a persistent volume if available and back up projects and exports elsewhere. The scripts detect a volume mounted at `/data`; otherwise they use instance storage by default.
- Make the Studio container port **8501** available via Vast's authenticated portal or an SSH tunnel. Do not expose the unauthenticated Studio or ComfyUI to the public internet.
- Confirm that the template's ComfyUI is running and can render an H3 clip first. Determine its **internal** API port and ComfyUI directory from the actual instance; do not assume a particular template port.

## 2. Install this version of the Studio

Copy this Studio directory, including the `vastai`, `studio`, and `comfyui_custom_nodes` directories, into the instance (for example `/data/minimax_h3_film_studio`). Ensure the copy includes the desired updates. A default Git clone can point to an older version if the changes have not been committed and published.

In the instance shell:

```bash
cd /data/minimax_h3_film_studio
# Set these to the actual ComfyUI path and internal port for your instance.
export COMFYUI_DIR=/path/to/ComfyUI
export H3_COMFYUI_PORT=8188
# If necessary, also set COMFYUI_PYTHON to the template's Python executable.
bash vastai/connect_vast_model.sh
```

The connector requires the existing ComfyUI API to be reachable; it will not intentionally start a second ComfyUI. It installs a separate Studio environment and helper nodes, writes Studio model paths, and starts the dashboard. It checks the selected ComfyUI Python for CUDA. If auto-detection is wrong, set `COMFYUI_PYTHON`, `H3_COMFYUI_INPUT_DIR` and `H3_COMFYUI_OUTPUT_DIR` explicitly before running it. The input and output directories must be accessible to both processes.

**Restart the template-managed ComfyUI service after the first setup** so it loads the installed nodes and extra model paths, then rerun the connector once ComfyUI is ready. Use Vast's own controls for that service; the Studio does not own it. Confirm the running template actually reads `ComfyUI/extra_model_paths.yaml`: a template using a different path configuration may need manual configuration. Adding adapter files also requires a ComfyUI restart to refresh model lists.

Alternatively, `vastai/provision.sh` uses an existing checkout at `$WORKSPACE/min9` without pulling or switching versions. For a fresh clone, set `H3_REPO_REF` to an **already published** branch or tag before running it. It will not fetch unpublished workspace changes.

## 3. Connect and test the workflow

1. Open Studio through the mapped port 8501 and ComfyUI through its Vast portal/tunnel.
2. In ComfyUI, load the H3 workflow appropriate to your checkpoint (for reference inputs, Ref2VA). Confirm it works by rendering a short clip.
3. Export **API Format** JSON. In Studio → Render Setup upload it and map the actual prompt, output prefix, duration/frame count and applicable reference-loader node IDs and inputs. Workflow IDs cannot safely be guessed.
4. To use a LoRA, download a compatible weight with Model Library, add and wire a loader in the ComfyUI graph, export it again, and configure its loader mapping in Studio. The catalog does not include the weights or automatically activate them. See `../docs/ADAPTER_LIBRARY.md` for task-specific restrictions; ControlNet and motion transfer require dedicated workflows. Some downloads are gated.
5. Render one short shot from Studio. Check ComfyUI history, output location, and playback before queueing a larger job. Review the H3 and individual adapter licenses for your use.

Run `bash vastai/status.sh` for API health and logs. For Studio errors, inspect `$H3_DATA_ROOT/logs/studio.log` (by default `/data/h3_film_studio/logs/studio.log` if `/data` is mounted). If the GPU runs out of memory, try a supported workflow/model configuration or a larger GPU; model file size is not the full runtime VRAM requirement. Stop the instance when finished to avoid ongoing charges.
