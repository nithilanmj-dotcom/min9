# Connect MiniMax H3 Film Studio to Vast.ai's official H3 model template

> For the current Vast H3 template integration, use [VAST_H3_QUICKSTART.md](VAST_H3_QUICKSTART.md). The older instructions below may refer to outdated ZIP names, ports, and startup behavior.

Use Vast's official [MiniMax H3 model page](https://vast.ai/model/minimax-h3). Its catalog entry is a preconfigured **ComfyUI / MiniMax H3** deployment.

## Recommended deployment

1. Open the Vast model page and click **Deploy Now**.
2. Use the **ComfyUI** engine and choose the **Flagship** variant if available.
3. Vast currently recommends **1× RTX PRO 6000 Server Edition**. NVIDIA lists the RTX PRO 6000 Blackwell Server Edition at **96 GB GDDR7 VRAM**. Check current instance availability and rental price in Vast's live deployment wizard.
4. Attach a persistent Vast volume mounted at `/data`. A 300–500 GB starting volume is practical for model components, references, projects and generated clips; larger projects need more.
5. Keep container TCP port **8188** exposed for the existing ComfyUI. Add container TCP port **8501** for the Film Studio dashboard.
6. Start the instance and confirm that the preconfigured ComfyUI page is working.

## Install and connect the Film Studio

Upload `MiniMax_H3_Film_Studio_v0.3_VastAI_ModelTemplate.zip` to `/workspace`, then run:

```bash
mkdir -p /data
unzip -o /workspace/MiniMax_H3_Film_Studio_v0.3_VastAI_ModelTemplate.zip -d /data
cd /data/minimax_h3_film_studio
bash vastai/connect_vast_model.sh
```

The connector searches for Vast's existing ComfyUI directory, checks its local API, and reuses the running service when available. It does not intentionally start a second ComfyUI server if the existing API responds. It installs the Studio app and its custom helper nodes, then starts the dashboard on port 8501. If the ComfyUI folder is non-standard, set `COMFYUI_DIR=/path/to/ComfyUI` before running the connector. If needed, also set `COMFYUI_PYTHON=/path/to/python`.

## Finish the workflow connection

1. Open Film Studio on the mapped external port for container port **8501**.
2. Open ComfyUI on the mapped external port for container port **8188**.
3. Load **Templates → Video → MiniMax H3 → Reference to Video**.
4. Verify the **BF16 Ref2VA** checkpoint is selected for reference-based character shots (not FL2VA).
5. Export the workflow as **API Format** JSON and upload it in Film Studio → Render Setup.
6. Map the actual node IDs for prompt text, reference inputs, frame count/duration and output filename prefix.
7. Run one short test shot and check that the Studio sees the output clip before queueing a longer sequence.

## Model and runtime notes

- The H3 family is 33B parameters. The pruned BF16 Ref2VA diffusion file is approximately 40 GB; text encoder and audio/video VAEs are separate components.
- The Vast listing describes clips of 4–15 seconds at 24 FPS and up to 2K. The open-weight H3 architecture documentation describes 768p base output. Do not assume native local 2K output unless the selected deployed workflow/model documentation explicitly confirms it.
- A 20-minute or feature-length film is rendered as many H3 shots and automatically assembled. It is not one H3 request.

## Output and persistence

If the model template has already launched ComfyUI, the connector tries to read the process's `--input-directory` and `--output-directory` arguments. If it finds no explicit paths, it uses the ComfyUI installation's default `input/` and `output/` folders. Check Film Studio → Render Setup if the output file is not detected. Back up project records and final films outside Vast's attached local volume; local volumes are host-specific and are not a substitute for off-instance backup.

## Commercial rights

Vast hosting does not grant commercial rights. Review the current MiniMax H3 licence for your entity, territory, festival screenings and commercial distribution before production. Keep written permission for any territory not covered by the applicable licence.
