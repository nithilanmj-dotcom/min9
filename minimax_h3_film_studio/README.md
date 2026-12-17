# MiniMax H3 Film Studio — Starter Framework (Vast.ai v0.2)

A local-first production manager for user-written animated films using **MiniMax H3 only** for generated video. It wraps ComfyUI's official native H3 workflows; it does not reimplement H3 inference.

## What this build includes

- Duration-driven project creation from 1 minute to 150 minutes (2.5 hours), plus custom durations.
- User-owned screenplay import. The screenplay is stored as a read-only source file and SHA-256 fingerprint; this application does not write, rewrite, expand, or alter it.
- Character, environment, prop, style, voice, audio, and motion-reference asset library.
- User-controlled production intake: the user supplies the screenplay, then enters scene/shot descriptions, character action, camera, lighting, dialogue, continuity and sound instructions. The app does not parse the story into new screenplay text, invent story, or write dialogue.
- The original screenplay is a read-only source of truth; scene/shot rows are a separate production plan entered by the user or imported from the provided CSV template.
- H3 prompt assembly from your production directions, with exact dialogue fields passed through unchanged.
- ComfyUI API connection and workflow API JSON upload. A binding map lets the user connect this app to the official H3 R2V template without guessing node IDs. Prompt, unique filename, and duration mappings are mandatory before rendering.
- Render queue, job state, shot versions, continuity notes, and output tracking.
- FFmpeg-based automatic assembly into one finished MP4. No manual clip joining is required.
- A small ComfyUI custom-node pack for prompt composition, H3 frame-grid planning, and shot metadata.

## Important status

This is a functional **starter/MVP**, not a fully validated commercial feature-film renderer. The ComfyUI H3 inference graph must be installed from ComfyUI's official Template Library and mapped once in the Studio's Render Setup. The user must run a first-shot validation before a long batch. GPU inference is not executed by this package itself; ComfyUI executes it.

## Quick start — Windows

1. Install ComfyUI and update it to a version supporting the H3 workflow you intend to use. For base T2V/I2V/R2V templates, ComfyUI documentation specifies 0.30.0+; follow the current docs for newer features.
2. Download and install the H3 model components described in `docs/MODEL_SETUP.md`.
3. Copy `comfyui_custom_nodes/ComfyUI-H3-Film-Studio` into `ComfyUI/custom_nodes/` and restart ComfyUI.
4. In ComfyUI, open **Template Library → Video → MiniMax H3 Reference to Video**. Save an **API Format** workflow JSON for the Studio.
5. Double-click `START_STUDIO_WINDOWS.bat` in this folder. The first launch creates a local Python environment and installs the Studio requirements.
6. In the Studio, create a project, import your own script, upload your references, define scenes/shots, then connect the API-format H3 workflow in **Render Setup**.
7. Map the positive prompt input, output prefix input, reference `LoadImage` nodes (if used), and identify the ComfyUI output directory. Generate one test shot before queuing the film.

## Linux

Run `bash start_studio.sh` from this folder. Install the custom nodes into the ComfyUI custom_nodes directory separately.

## Why the workflow is mapped instead of bundled as a hard-coded graph

ComfyUI's official H3 workflow has nested/subgraph behaviour and node IDs can change as templates evolve. This project intentionally does not ship an invented or stale H3 graph. Load the current official H3 R2V template, save it in API format, and map its actual node IDs in Studio. This keeps the generation engine native and maintainable.

## Model selection

The target checkpoint is the **pruned BF16 Ref2VA** file (approximately 40 GB). It is not the whole model installation. You also need the H3 text encoder and video/audio VAEs. The Studio does not download model weights automatically.

For reference-driven shots use the Ref2VA official workflow. If you need text-to-video or first/last-frame generation, use the corresponding official H3 FL2VA workflow and configure a separate workflow mapping. The model family remains MiniMax H3 only.

## Screenplay ownership guarantee

- Script import is stored under the project as the source artifact.
- The app stores a SHA-256 fingerprint and checks it before export.
- The app has no screenplay-generation feature and no script rewrite button.
- Shot direction is entered separately by the user; the Studio compiles only production instructions into the H3 prompt.
- Dialogue text is passed through as supplied. It is not paraphrased.

## Automatic film assembly

The Studio assembles approved/rendered shot files in shot order using FFmpeg. It normalizes frame rate, dimensions, pixel format, audio sample rate, and duration before concatenation. The result is one MP4. This is automated assembly, not a claim that a 20-minute shot can be inferred in one H3 call: H3 generates short clips and the Studio queues them individually.

## Tests

From this folder:

```bash
python -m unittest discover -s tests -v
```

## Licence and commercial use

The Studio code is provided under the MIT licence in `LICENSE`. This does **not** grant rights to MiniMax H3 weights, third-party assets, fonts, music, voices, or generated outputs. Read `docs/COMMERCIAL_USE.md` and the current MiniMax H3 Community License before commercial production or distribution.

## Vast.ai deployment

A Vast.ai deployment guide and launch scripts are included in `vastai/`. See [`vastai/README_VASTAI.md`](vastai/README_VASTAI.md). The package can run ComfyUI and the Film Studio in the same container, store project/model/output data on an attached Vast volume mounted at `/data`, and expose the ComfyUI and Studio services on container ports 8188 and 8501.

For Vast.ai, extract this package under `/workspace/minimax_h3_film_studio`, run `bash vastai/setup_vastai.sh`, then `bash vastai/start_services.sh`. The installer does not download model weights.


## Vast.ai official MiniMax H3 model template

For the simplest deployment, use Vast's official [MiniMax H3 model page](https://vast.ai/model/minimax-h3), then connect the Film Studio to its preconfigured ComfyUI service. See `vastai/VAST_MODEL_TEMPLATE_INTEGRATION.md` and run `bash vastai/connect_vast_model.sh`.


## Adapter library (v0.4)

The **Model Library** page and `studio.lora_manager` installer support the supplied 3D-style, third-person, camera-motion, Turbo/HyperFlow, Motion Transfer and H3 Fun ControlNet assets. See `docs/ADAPTER_LIBRARY.md` for exact model names, triggers, strength starting points, workflow requirements and compatibility warnings.

- Ordinary adapters install to `models/loras/`.
- ControlNet weights install to `models/model_patches/`.
- Motion Transfer native workflow JSONs are saved to `workflow_library/motion_transfer/`.
- In Render Setup, map each installed LoRA to an actual loader node in the exported API workflow. The Studio never guesses node IDs or rewires the graph.

Weights are downloaded on demand; they are not included in this ZIP. Gated Hugging Face repositories require the user to accept the terms and authenticate.
