# Run MiniMax H3 Film Studio on Vast.ai

> For the current Vast H3 template integration, use [VAST_H3_QUICKSTART.md](VAST_H3_QUICKSTART.md). The older instructions below may refer to outdated ZIP names, ports, and startup behavior.

This package runs **ComfyUI and the Film Studio in the same Vast.ai container**. ComfyUI runs MiniMax H3 inference; the Studio manages projects, user-supplied shot instructions, queue state, and automatic MP4 assembly.

## 1. Recommended Vast.ai instance

For the **40 GB pruned BF16 Ref2VA checkpoint**, choose a CUDA/PyTorch-capable Linux image and a GPU with **80 GB VRAM or more** as the preferred starting point. This is a recommendation, not a guarantee: the 40 GB weight file is not the entire runtime memory requirement. H3 also needs a Qwen3-VL text encoder, video/audio VAEs, intermediate activations, and video decode memory. ComfyUI's current guide advises choosing a checkpoint that fits the available VRAM and warns that CPU offload is slower when VRAM is tight.

Suggested instance planning:

| Resource | Suggested starting point |
|---|---|
| GPU | 1 × 80 GB GPU (A100 80 GB / H100 80 GB class) or larger |
| System RAM | 128 GB minimum target; 256 GB preferred for offload / large projects |
| CPU | 16+ vCPU preferred |
| Persistent storage | 200 GB minimum to start; 300–500 GB is more comfortable for model files, references, renders and multiple projects |
| OS/image | Linux CUDA/PyTorch image; use a current ComfyUI image or a PyTorch image with CUDA-enabled Torch |

If a smaller GPU is used, do not assume the BF16 checkpoint will fit. You may need a different precision checkpoint or a supported offload configuration. This Studio does not automatically convert BF16 weights to another precision.

## 2. Create the Vast.ai instance

1. In Vast.ai, select a current CUDA/PyTorch or ComfyUI-compatible Linux template.
2. Prefer the **Jupyter + SSH** launch mode for initial setup.
3. Add TCP container ports **8188** (ComfyUI) and **8501** (Film Studio). Vast maps these to external ports; the external port numbers may differ.
4. Attach a Vast local volume. Vast currently mounts attached volumes at `/data`; this package detects that mount and stores project data and model assets there.
5. Give the instance enough container disk for the ComfyUI code, Python environments, temporary decode files and logs, even when the model library is on `/data`.

Vast documents that local volumes are tied to the physical host where they were created and cannot be attached to a different host. Back up your projects and final films to storage outside that volume before deleting the instance or moving to another host.

## 3. Upload and extract this Studio package

Upload `MiniMax_H3_Film_Studio_v0.2_VastAI.zip` to `/workspace` using Jupyter's file browser or `scp`. With the Vast volume mounted at `/data`, extract the application code onto that volume so the On-start script survives container recreation:

```bash
mkdir -p /data
unzip -o /workspace/MiniMax_H3_Film_Studio_v0.2_VastAI.zip -d /data
cd /data/minimax_h3_film_studio
```

If you do not attach a `/data` volume, extract under `/workspace/minimax_h3_film_studio`, but note that the fallback location is not persistent storage.

## 4. Install and configure

Run once after the ZIP is extracted:

```bash
bash vastai/setup_vastai.sh
```

The installer:

- Installs FFmpeg and Git if missing (when `apt-get` is available).
- Finds an existing ComfyUI installation or clones the official ComfyUI repository into the persistent data area (`/data/h3_film_studio/ComfyUI`) when a Vast volume is mounted and no installation is found.
- Checks that the ComfyUI Python environment can see CUDA-enabled PyTorch.
- Installs this Studio's Python requirements into a separate virtual environment without deliberately replacing the container's Torch build.
- Installs the Studio's utility custom nodes into `ComfyUI/custom_nodes/`.
- Adds a ComfyUI `extra_model_paths.yaml` entry for persistent model storage.
- Sets project data, ComfyUI input, and ComfyUI output paths under the detected `/data/h3_film_studio` persistent volume when present.

The setup script does **not** download the H3 weights; they are large files and must be obtained from the official Comfy-Org model repository.

If ComfyUI is installed in a non-standard path, set `COMFYUI_DIR` before running setup, for example:

```bash
COMFYUI_DIR=/workspace/apps/ComfyUI bash vastai/setup_vastai.sh
```

When no ComfyUI installation is detected, a new clone is stored at `/data/h3_film_studio/ComfyUI` if the attached volume is mounted; otherwise it is stored at `/workspace/ComfyUI`.

If ComfyUI uses a dedicated Python environment, set `COMFYUI_PYTHON` to that environment's Python executable.

## 5. Put the H3 files in the persistent model folders

After setup, use these folders:

```text
/data/h3_film_studio/models/
├── diffusion_models/
│   └── minimax_h3_ref2va_pruned_bf16.safetensors
├── text_encoders/
│   └── qwen3vl_32b_minimax_h3_*.safetensors
├── vae/
│   ├── minimax_h3_video_vae_*.safetensors
│   └── minimax_h3_audio_vae_fp32.safetensors
├── loras/
└── embeddings/
```

Use the exact compatible BF16 pruned Ref2VA filename shown by the current official Comfy-Org model repository/template. The current repository identifies `minimax_h3_ref2va_pruned_bf16.safetensors` as a 40.2 GB file. The text encoder and both VAEs are separate files; the diffusion checkpoint alone is not a complete model installation. A quantized Qwen3-VL text encoder such as the listed NVFP4 AWQ variant may reduce disk/RAM pressure while retaining the requested BF16 Ref2VA diffusion checkpoint, but select only a variant supported by the current official H3 workflow.

Optional Hugging Face CLI download for the 40.2 GB checkpoint (install `huggingface_hub` first if the `hf` command is unavailable):

```bash
python -m pip install -U huggingface_hub
hf download Comfy-Org/MiniMax-H3 diffusion_models/minimax_h3_ref2va_pruned_bf16.safetensors --local-dir /data/h3_film_studio/models
```

The setup script configures ComfyUI's `extra_model_paths.yaml` to scan these persistent directories. Restart ComfyUI after adding model files so its model lists refresh.

## 6. Start the services

```bash
bash vastai/start_services.sh
```

This starts:

- ComfyUI API/UI on container port 8188.
- MiniMax H3 Film Studio on container port 8501.

It uses the following persistent paths:

- Projects: `/data/h3_film_studio/projects`
- H3 models: `/data/h3_film_studio/models`
- ComfyUI input: `/data/h3_film_studio/comfyui_input`
- ComfyUI output: `/data/h3_film_studio/comfyui_output`
- Logs: `/data/h3_film_studio/logs`

If `/data` is not mounted, the script falls back to `/workspace/h3_film_studio_data`. That fallback is not a substitute for an attached persistent volume.

## 7. Open the interfaces

In the Vast.ai instance page, use the mapped external port for:

- **8501** → MiniMax H3 Film Studio.
- **8188** → ComfyUI.

Alternatively, use SSH port forwarding:

```bash
ssh -p <VAST_SSH_PORT> root@<VAST_PUBLIC_IP> \
  -L 8501:127.0.0.1:8501 \
  -L 8188:127.0.0.1:8188
```

Then open `http://127.0.0.1:8501` and `http://127.0.0.1:8188` locally.

**Security:** ComfyUI and this MVP Streamlit app do not add user authentication. Prefer Vast's authenticated Instance Portal or an SSH tunnel; do not expose unauthenticated services to an untrusted public network.

## 8. Configure the official H3 workflow once

1. Open ComfyUI on port 8188.
2. Open Template Library → Video → MiniMax H3 → Reference to Video.
3. Confirm the BF16 **Ref2VA** checkpoint, compatible text encoder and both VAEs load. Do not accidentally select the FL2VA checkpoint for the reference-to-video graph.
4. Save/export the workflow using **API Format**.
5. Open the Film Studio on port 8501 → create/open a project → Render Setup.
6. Upload the API-format JSON. Set the prompt, filename-prefix, frame-count/duration and reference-loader mappings using the actual node IDs in that exported workflow.
7. Test ComfyUI connection and render one short shot before queueing a larger batch.

The Studio does not guess node IDs because ComfyUI workflow templates evolve. The queue needs the correct mapping from the currently installed official H3 graph.

## 9. Start automatically after a Vast restart

After the first successful setup, put this command into the Vast template's **On-start Script** field (for the recommended `/data` install):

```bash
bash /data/minimax_h3_film_studio/vastai/vastai_onstart.sh
```

If you installed the code under `/workspace`, use that path instead. Vast's SSH/Jupyter launch modes replace the Docker entrypoint with Vast's startup process, so use the On-start Script field for service startup rather than relying on the original Docker entrypoint.

## 10. Check, stop and troubleshoot

```bash
bash vastai/status.sh
bash vastai/stop_services.sh
```

Logs are stored at:

```text
/data/h3_film_studio/logs/comfyui.log
/data/h3_film_studio/logs/studio.log
```

Common issues:

- **CUDA unavailable:** choose a GPU-backed CUDA/PyTorch image and ensure `COMFYUI_PYTHON` points to the Python environment with CUDA-enabled Torch.
- **Studio opens but ComfyUI does not:** check port 8188 mapping and `comfyui.log`.
- **ComfyUI opens but H3 model is missing:** verify `extra_model_paths.yaml`, folder names and exact filenames, then restart ComfyUI.
- **Out of memory:** the BF16 pruned diffusion checkpoint is about 40 GB before runtime memory, text encoder, VAEs and activations. Use more VRAM or a documented offload/precision configuration; do not assume the 40 GB file size equals total VRAM need.
- **Film Studio says no output file:** ensure the API workflow's Save Video node writes into the configured ComfyUI output directory, and confirm the Studio's Render Setup paths.
- **Vast instance was replaced or destroyed:** attached Vast local volumes are host-specific. Restore from your external backup.

## 11. Commercial-use gate

Do not treat deployment on Vast.ai as granting commercial rights. ComfyUI's current MiniMax H3 guide states that local commercial use of H3-generated outputs requires a MiniMax commercial licence available through Comfy. Confirm licence coverage for your planned production and festival territories before making or distributing a commercial film. See `../docs/COMMERCIAL_USE.md` and the official guide:

- https://docs.comfy.org/tutorials/video/minimax/minimax-h3#commercial-licensing
- https://comfy.org/minimax/license

This guide is operational documentation, not legal advice.
