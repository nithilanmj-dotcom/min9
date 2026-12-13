# Connect the official MiniMax H3 workflow to the Film Studio

## Why the Studio asks for an API workflow export

The official ComfyUI H3 R2V template contains native subgraphs and references. Node IDs can change between template releases. Rather than ship a guessed graph that could silently misroute references, this Studio asks you to load the current official workflow and save it in API format once.

## Steps

1. Start ComfyUI and open **Template Library → Video → MiniMax H3 → Reference to Video**.
2. Confirm the workflow loads all H3 components without missing-model errors.
3. Save/export **API Format JSON**. Do not upload a normal UI workflow JSON; the Studio validates API-format nodes (`class_type` and `inputs`).
4. In the Studio's **Render Setup**, upload the JSON file.
5. Select the actual prompt node ID and its text input from the node list. If the graph uses multiple text fields, the starter UI currently maps the primary prompt field; you can connect the custom ComfyUI `H3 Film Prompt Builder` output to the appropriate positive prompt conditioning node in the graph before exporting.
6. Select the video output node and its `filename_prefix` field so every shot/version is saved under a unique project/shot/version path. This mapping is required to avoid accidental overwrites.
7. Add reference mappings as JSON. Example:

```json
[
  {
    "asset_id": "paste-an-asset-id-from-the-Assets-page",
    "node_id": "paste-real-LoadImage-node-id",
    "input_name": "image"
  }
]
```

For video/audio references, use the correct native loader nodes in the official R2V graph and configure the ComfyUI input directory in Render Setup. Map the asset ID to the node that accepts the selected file name. The Studio stages local video/audio reference files in that input directory; it does not invent loader nodes.

8. Map the frame-count / latent-duration widget used by the current H3 workflow. The Studio requires a valid prompt, filename-prefix, and duration binding before a job will run.
9. Ensure the ComfyUI output directory is set to the real `ComfyUI/output` folder on the same host.
10. Test the ComfyUI connection.
11. Render one test shot and verify that the output appears in the Studio. Only then queue a full scene or film.

## Reference limits

The H3 R2V interface supports up to 9 reference images, 3 reference videos and 3 reference audio clips per generation request, with no more than 12 mixed reference files. Reference videos must be 2–15 seconds each and no more than 15 seconds combined. The Studio checks these caps when mapped references are submitted. The Studio validates these limits for mapped assets. The whole library can contain more files; only references assigned to the current shot are sent.

## Important sampler note

Use the official R2V workflow for reference-driven shots. The ComfyUI H3 guide warns that a reference-conditioning node which does not reach the sampler may be silently ignored. Check the official graph wiring.

## Draft / final settings

For final shots that must match character references, begin with the base 20–25-step schedule rather than a 4-step turbo setup. Turbo is useful for fast tests, but ComfyUI's H3 guide warns that very short reference schedules can weaken reference adherence. Validate your own visual style and hardware first.
