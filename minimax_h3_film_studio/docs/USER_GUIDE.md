# User guide

## 1. Start and create a project

Run the Windows launcher or `python start_studio.py` after installing requirements. Choose the intended total film duration. The 150-minute option represents a 2.5-hour feature. The duration is an editing target, not a single H3 model request.

## 2. Import your screenplay

Upload TXT, Markdown, Fountain, FDX, DOCX or PDF. The original bytes are saved as supplied, and the Studio stores a SHA-256 fingerprint. A display-only text extraction may be shown for review. The app does not edit this file or produce alternative script text.

## 3. Upload your production bible and references

Upload character images, turnarounds, expression sheets, environment layouts, props, style frames, voice samples and permitted motion references. Give assets stable IDs/names. You can upload more references to the project library than H3 can accept in one request.

## 4. Plan shots from your own screenplay

Create shots manually or fill in the supplied CSV manifest and bulk-import it. For each shot, write the exact production directions: duration, selected assets, script excerpt, art style, character rules, environment rules, action, camera, light, continuity, exact dialogue, and sound direction.

The built-in prompt compiler only arranges those fields into a structured H3 prompt. It does not create or change the story.

## 5. Connect ComfyUI

Load the official H3 R2V template. Save in API format, upload it in Render Setup, and map prompt / duration / filename / reference inputs using the node IDs in that exact file. Map only actual file widget inputs, not connected socket values. For video/audio references, configure the ComfyUI input directory and map the correct video/audio loader nodes.

## 6. Run a one-shot test

Test connection, queue one shot, inspect the output, approve or reject it. Check that references actually influence the render and the H3 reference-conditioning branch reaches the sampler. Check the selected output folder and naming pattern.

## 7. Render and review

Queue planned shots. The render worker submits one shot at a time to ComfyUI, waits for completion, and copies the result into the project render folder. Failed shots can be retried. Approved shots are preserved separately from rejected and unreviewed renders.

Keep the Streamlit Studio process and ComfyUI process running while rendering. The starter worker is sequential; it does not coordinate multiple GPU machines.

## 8. Assemble the film

Install FFmpeg and ffprobe, ensure all intended shots are approved, then use Film Assembly. It normalizes the clips and creates one MP4 in the project's `exports` folder. The assembler follows scene/shot number order and trims/pads each clip to the approved shot duration. It adds silent audio when a clip has no audio stream so the final MP4 has a consistent audio layout.

## 9. Check before festival delivery

Review the full master from beginning to end. Verify actual runtime, continuity, subtitles, audio levels, end credits, aspect ratio, frame rate and the specific festival's codec/container/DCP requirements. Do not assume one export profile fits all festivals.
