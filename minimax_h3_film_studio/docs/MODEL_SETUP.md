# MiniMax H3 model setup — 40 GB pruned BF16 target

## Target checkpoint

For this Studio's reference-driven animation pipeline, use the Comfy-Org single-file checkpoint:

- **`minimax_h3_ref2va_pruned_bf16.safetensors`** — 40.2 GB, pruned BF16 (verified in the current Comfy-Org repository listing).
- Optional second task-family checkpoint: **`minimax_h3_fl2va_pruned_bf16.safetensors`** — approximately 40 GB, for text-to-video / first-and-last-frame workflows.

Official Comfy-Org model repository: <https://huggingface.co/Comfy-Org/MiniMax-H3>

Verified checkpoint file page: <https://huggingface.co/Comfy-Org/MiniMax-H3/blob/main/diffusion_models/minimax_h3_ref2va_pruned_bf16.safetensors> (40.2 GB; repository file page displays a SHA-256 checksum).

The 40 GB is the diffusion/transformer checkpoint file only. It is not the entire model stack. ComfyUI also requires a compatible text encoder plus separate video and audio VAEs.

## Recommended ComfyUI model folders

```text
ComfyUI/
└── models/
    ├── diffusion_models/
    │   ├── minimax_h3_ref2va_pruned_bf16.safetensors
    │   └── minimax_h3_fl2va_pruned_bf16.safetensors   # optional FL2VA workflow
    ├── text_encoders/
    │   └── qwen3vl_32b_minimax_h3_bf16.safetensors
    └── vae/
        ├── minimax_h3_video_vae_fp16.safetensors      # or documented compatible int8 ConvRot VAE
        └── minimax_h3_audio_vae_fp32.safetensors
```

The Comfy-Org repository also lists quantised text encoder variants. A current ComfyUI H3 template commonly uses the NVFP4 AWQ Qwen3-VL encoder to reduce memory pressure while the Ref2VA diffusion checkpoint remains BF16. Use only text-encoder and VAE variants supported by the current official H3 template; do not substitute unrelated components.

For Vast.ai, the v0.2 deployment scripts create persistent model folders under `/data/h3_film_studio/models/` and add them to ComfyUI via `extra_model_paths.yaml`. See `vastai/README_VASTAI.md`.

## Why Ref2VA is the primary checkpoint

Ref2VA is the reference-to-audio-video task family. It accepts text with reference images, videos and/or audio. That makes it the most suitable primary H3 mode for shots that need supplied character, environment, motion, or voice references. FL2VA is the separate text/first-last-frame task family. Both are MiniMax H3.

## ComfyUI version

ComfyUI's current H3 guide specifies 0.30.0+ for base T2V/I2V/R2V templates. Update ComfyUI before installing the workflow, and use a current template from its Template Library rather than an old exported graph.

## Hardware planning warning

A 40 GB BF16 checkpoint file cannot be assumed to fit in 32 GB of GPU VRAM. The checkpoint also needs runtime activations, text encoder and VAEs. Loading may involve offload and substantial system RAM; throughput may be slow. Run a single-shot test before planning a film render. Do not assume the file size equals VRAM use or that it will run on an RTX 3090/5090 without appropriate offload settings.

## Official sources

- Model card: <https://huggingface.co/MiniMaxAI/MiniMax-H3>
- Comfy-Org model packaging and exact file names: <https://huggingface.co/Comfy-Org/MiniMax-H3>
- ComfyUI H3 guide: <https://docs.comfy.org/tutorials/video/minimax/minimax-h3>
