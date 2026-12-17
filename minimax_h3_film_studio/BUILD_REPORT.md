# Build report — MiniMax H3 Film Studio v0.1

Build date: 2026-12-13

Package version: 0.2 (Vast.ai deployment added)

## Included

- Streamlit project-management interface.
- User-owned screenplay import stored byte-for-byte with SHA-256 verification.
- Project duration settings from 1 to 150 minutes, plus custom duration.
- Asset library for character, environment, props, visual style, voice, audio and motion-reference assets.
- User-directed shot planner and CSV shot-manifest import.
- H3 prompt compiler that arranges supplied production directions without generating or rewriting story/dialogue.
- ComfyUI API client and configurable mapping to the current official H3 Ref2VA API workflow.
- Sequential render queue, per-shot versions, approvals and retries.
- Automatic FFmpeg assembly into a single MP4.
- Custom ComfyUI utility nodes for prompt composition, the H3 17k+5 frame grid, and shot metadata.
- Commercial-use and festival-territory checklist.

## Validation performed in this build environment

- Unit tests: 9 passed.
- Python syntax compilation: passed for Studio modules, custom nodes and launcher.
- FFmpeg assembly smoke test: passed using two synthetic 1-second clips; produced a single MP4 of approximately 2.02 seconds.
- Uploaded text-bible persistence was tested, including the per-project extracted-text folder.
- H3 non-model guard and required prompt/output/duration workflow mappings were tested.

## Not validated here

- Streamlit UI was not launched because Streamlit is not installed in the build environment. The Windows launcher installs the dependencies into a local virtual environment on first use.
- No GPU or MiniMax H3 checkpoint was available, so actual H3 inference was not tested.
- The exact official ComfyUI workflow/API node IDs change by template version. The user must export the current official H3 R2V workflow in API format and map the actual prompt, filename, duration and reference inputs in Render Setup.
- The render worker is single-machine and sequential. It is an MVP, not a distributed production render farm.

## Important production limits

- H3 creates short clips; the Studio queues individual shots and assembles approved shots automatically. It does not generate a long film in one inference call.
- The current assembler performs technical normalization and hard-cut concatenation. It does not autonomously create artistic transitions, colour grading, subtitles, titles, or final sound mastering.
- The user supplies all screenplay, dialogue and creative shot direction. No screenplay-writing or rewriting feature is included.
- The 40 GB BF16 Ref2VA file is only the video-model checkpoint, not the full H3 installation. Follow `docs/MODEL_SETUP.md` for the compatible text encoder and video/audio VAEs.
- The framework's MIT licence covers only this original framework code. It does not grant rights to MiniMax H3 weights, third-party content or distribution territories. Follow `docs/COMMERCIAL_USE.md` and obtain legal/licensing clarification for intended festival territories.


## Vast.ai deployment update (v0.2)

- Added Vast.ai setup, startup, on-start, stop and status scripts.
- Added persistent `/data/h3_film_studio` storage layout for models, project files, ComfyUI inputs/outputs and logs when an attached Vast volume is mounted at `/data`.
- Added ComfyUI `extra_model_paths.yaml` entry to scan the persistent H3 model folders.
- Added dual-service launcher for ComfyUI (8188) and Film Studio (8501).
- Added environment-driven Studio/ComfyUI paths and public bind configuration.
- Updated licensing guidance to reflect current ComfyUI H3 documentation requiring a MiniMax commercial licence for locally generated commercial outputs.
- Vast.ai deployment scripts have been syntax-checked locally; no live Vast.ai instance or GPU was available for end-to-end inference validation.


## v0.3 Vast.ai model-template integration

Added `vastai/connect_vast_model.sh` and `vastai/VAST_MODEL_TEMPLATE_INTEGRATION.md` for Vast's official MiniMax H3 ComfyUI model catalog deployment. The connector searches for an existing ComfyUI installation, checks the local API, and reuses the running service when available. It attempts to read the server process input/output paths for Film Studio clip discovery.

Validation: shell syntax checks and Python unit tests. No live Vast.ai instance or GPU inference was available during this build; actual model-template path discovery and end-to-end rendering must still be checked on the deployed instance.


## v0.4 adapter integration

- Added a curated Hugging Face adapter catalog and selective `huggingface_hub` downloader.
- Added a Model Library page with installed-weight inventory and per-model install actions.
- Added explicit API-workflow LoRA loader bindings: selected filename, strength and optional prompt trigger are applied only to user-mapped existing loader nodes.
- Added persistent `model_patches` directory and ComfyUI extra-model-path registration for Vast.ai.
- Added Motion Transfer workflow download staging and adapter compatibility documentation.
- Corrected the ControlNet recommendation: installer selects the current Comfy-Org Fun ControlNet Union 2.0 pruned BF16 patch (8.38 GB), not the legacy Alibaba-PAI original.
- Added tests for LoRA loader mapping and trigger injection.

Not validated: live Hugging Face downloads, gated repository access, actual H3 inference, GPU compatibility, and end-to-end ControlNet/Motion Transfer execution. Motion Transfer and ControlNet still require their dedicated compatible ComfyUI graphs; downloading a weight does not activate or rewire those workflows.
