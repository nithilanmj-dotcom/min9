# ComfyUI-H3-Film-Studio custom nodes

Copy this folder into `ComfyUI/custom_nodes/ComfyUI-H3-Film-Studio/` and restart ComfyUI.

Nodes supplied:

- **H3 Film Prompt Builder (User Direction)** — combines fields you wrote into one prompt string. It does not write or rewrite the screenplay.
- **H3 Frame Grid Planner (17k+5)** — rounds requested shot length to H3's documented frame grid at 24 FPS and warns when outside the typical trained duration.
- **H3 Film Shot Metadata / Filename** — creates a stable project/scene/shot/version prefix.

These are utility nodes only. They do not contain H3 weights or implement a video model. Connect prompt output to the text-conditioning input on the official MiniMax H3 workflow. Keep the official H3 reference-conditioning branch connected to the sampler; ComfyUI documentation warns that a reference node disconnected from the sampler is ignored.
