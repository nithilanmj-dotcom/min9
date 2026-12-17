# MiniMax H3 adapter and control library

This add-on extends the Film Studio's Vast.ai model-template setup. It does **not** bundle weights in the ZIP. Use the **Model Library** page or run the installer from the Studio root:

```bash
python -m pip install -r requirements.txt
python -m studio.lora_manager list
python -m studio.lora_manager install --id solricks_3d
```

For private/gated Hugging Face repositories, first accept the repository's terms on Hugging Face and authenticate in the same environment (`hf auth login`, or set `HF_TOKEN`). SOLRICKS is gated. Downloads are selective; the installer does not clone entire model repositories.

## Installed model locations

- Ordinary LoRAs: `$H3_MODEL_ROOT/loras/` (Vast default: `/data/h3_film_studio/models/loras/`)
- ControlNet model patches: `$H3_MODEL_ROOT/model_patches/` (Vast default: `/data/h3_film_studio/models/model_patches/`)
- Downloaded Motion Transfer workflow JSONs: `workflow_library/motion_transfer/`

The Vast setup script adds both `loras/` and `model_patches/` to ComfyUI's persistent `extra_model_paths.yaml`. Restart ComfyUI after adding weights.

## Catalog

| Adapter | Repository / exact files | Prompt trigger | Starting strength / mode |
|---|---|---|---|
| Stylized 3D animation | `SOLRICKS/3D-Animation-Style-MiniMax-H3` (all `.safetensors` in repo) | `3dsrx` | I2V 0.4; T2V 0.8 |
| Game CG / third-person | `WarmBloodAban/Minimax_H3_LoRAs` (repo `.safetensors`) | `third-person perspective`, `over-the-shoulder camera` | 0.7; source says 0.6–0.85 |
| Camera motion | `camera_motion_h3_lora_v1_1000_pruned.safetensors` OR `camera_motion_h3_lora_v1_3000_pruned.safetensors` from `Jojocodex/minimax-h3-Camera-Motion-lora` | `camera motion` — put at prompt start | 0.8–1.0; default 0.9 |
| LightX2V Ref2V Turbo | `minimax_h3_ref2v_turbo_4step_v0.1_comfyui_resized_avg_rank_21_bf16.safetensors` from `drbaph/MiniMax-H3-Turbo-Lora-ComfyUI` | none | 1.0; 4-step Ref2V workflow only |
| HyperFlow 8-Step | `minimax_h3_hyperflow_8step_v1.0_comfyui_pruned_bf16.safetensors` | none | 1.0; 8-step pruned/curve-form base |
| Motion Transfer v1.0 / TARA | `minimax_h3_motion_transfer_v1.0_ref2va.safetensors`, `minimax_h3_motion_transfer_tara_v1.0_ref2va.safetensors` from `Alissonerdx/Minimax-H3-ComfyUI` | `motion_transfer:` | 1.0; use matching downloaded native workflow |
| Fun ControlNet Union 2.0 | `minimax_h3_fun_controlnet_union_2.0_pruned_bf16.safetensors` from `Comfy-Org/MiniMax-H3` | none | Not a LoRA; separate control workflow |

### Compatibility warnings that matter

1. **Do not stack all adapters.** Start with one style/camera adapter. Turbo adapters are sampling accelerators and should be used only with their matching step count, sampler/scheduler and compatible task/base.
2. **Ref2V vs FL2V:** the selected LightX2V adapter above is Ref2V-specific. Do not use the FL2V 4/8-step files in the Studio's Ref2VA workflow unless you switch to a matching FL2V graph and model family.
3. **HyperFlow:** the catalog selects the pruned/curve-form variant. Its recommended eight-step sigma points are:
   `1.0, 0.9939097854, 0.9842874953, 0.9660637197, 0.9230769231, 0.8349423898, 0.6968520491, 0.4687533149, 0.0`.
   Use the corresponding H3 HyperFlow workflow/scheduler settings; do not simply change a standard 20–25-step graph to eight steps.
4. **Motion Transfer:** this is not a generic plug-in LoRA switch. The repository supplies separate Guide Latents and TARA native workflows. Its published v1.0 and TARA adapters already include training adapter V2; do not load that adapter a second time. The documented workflow needs current ComfyUI, ComfyUI-BFSNodes 1.115.33+ and VideoHelperSuite. TARA's fused Comfy Kitchen route additionally requires the repository's modified temporal extension; its supplied Flash/PyTorch path avoids that optional fused-kernel requirement.
5. **ControlNet correction:** the Alibaba-PAI repository describes a legacy ~6.8 GB original ControlNet and explicitly points users to 2.0. The installer therefore downloads the current Comfy-Org `minimax_h3_fun_controlnet_union_2.0_pruned_bf16.safetensors` (8.38 GB), not the legacy original. It is a model patch, not a LoRA. The old Comfy-Org pruned BF16 patch is 4.22 GB. The patch must be connected through a compatible native H3 ControlNet workflow/node; installing the file alone does not lock depth/pose/edges.
6. **Third-person adapter:** its model card describes a MiniMax-H3 INT8 reference architecture. Do not assume it is interchangeable with every BF16/quantized base. Test on the exact base installed in your Vast template.
7. **3D style:** the SOLRICKS card states it was prepared for T2V and that the style carries over to I2V; I2V strength is 0.4. The repository is gated, so the installer cannot bypass its access terms.

## Connect adapters to the Film Studio render graph

The Film Studio intentionally refuses to guess ComfyUI node IDs. Model files being present in `models/loras` does not activate them.

1. In ComfyUI, add the appropriate LoRA loader(s) to the official H3 graph and wire each loader's MODEL output into the next model-consuming node in the correct order. For standard `LoraLoaderModelOnly`, the editable fields are `lora_name` and `strength_model`.
2. Export **Save (API Format)** and upload that API workflow in **Render Setup**.
3. In **Render Setup → Adapter / LoRA mappings**, add a JSON entry for each loader node. Example:

```json
[
  {
    "enabled": true,
    "node_id": "REAL_NODE_ID_FROM_API_JSON",
    "name_input": "lora_name",
    "strength_input": "strength_model",
    "model_file": "YOUR_INSTALLED_FILE.safetensors",
    "strength": 0.4,
    "trigger": "3dsrx"
  }
]
```

Use the exact filename shown in the ComfyUI LoRA dropdown. The Studio sets only those existing unconnected loader widgets and appends each configured trigger to the positive prompt. It does not add or rewire nodes automatically. For `camera motion`, the repository says the trigger belongs at the **beginning** of the prompt; if strict ordering is important, put it manually at the beginning of the shot's visual-style/action prompt and leave the mapping's `trigger` empty.

4. Render a single test shot. Verify the ComfyUI graph's actual MODEL wiring and sampler settings before queueing the film.
5. For Motion Transfer and ControlNet, import the downloaded dedicated workflow into ComfyUI and use its matching inputs/nodes. Do not attempt to activate those modes by adding their filename to a generic LoRA loader list.

## Sources and licensing

Each adapter has its own repository and license. This Studio's MIT license does not cover third-party weights. Check the repository license and any upstream MiniMax H3 terms before use, especially for commercial distribution. Repository links:

- https://huggingface.co/SOLRICKS/3D-Animation-Style-MiniMax-H3
- https://huggingface.co/WarmBloodAban/Minimax_H3_LoRAs
- https://huggingface.co/Jojocodex/minimax-h3-Camera-Motion-lora
- https://huggingface.co/drbaph/MiniMax-H3-Turbo-Lora-ComfyUI
- https://huggingface.co/Alissonerdx/Minimax-H3-ComfyUI
- https://huggingface.co/Comfy-Org/MiniMax-H3
- https://huggingface.co/alibaba-pai/MiniMax-H3-Fun-Controlnet-Union
