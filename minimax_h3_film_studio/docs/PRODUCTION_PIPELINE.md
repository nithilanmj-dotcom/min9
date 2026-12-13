# Production pipeline and operating rules

## The screenplay belongs to the user

The Studio is not a scriptwriter. The user supplies the screenplay and all story decisions. The application stores the uploaded original screenplay bytes unchanged and records its SHA-256 hash. It has no screenplay generation, rewrite, story expansion, or dialogue editing feature.

The Studio asks for production instructions at scene/shot level: character reference IDs, environment reference IDs, framing, camera move, action, expression/performance, lighting, continuity-in/out, exact dialogue, and audio direction. The H3 prompt builder compiles only these user-provided production notes.

## Film length

The project may be 1–150 minutes or a custom duration. H3 does not generate an entire feature film in one request. The Studio plans and queues individual H3 clips, then assembles approved clips into a single MP4 automatically.

H3 is trained for short clips, typically about 5–15 seconds. The local ComfyUI node frame count follows the 17k+5 grid at 24 FPS. The Studio's frame planner computes the next valid frame count and the final assembler trims/pads shots to the user's approved editor duration.

## Manual creative control

The user decides the content of every shot. The app supports individual shot records and a CSV import for large projects. It does not autonomously create plot beats, add dialogue, or change the order of the user's story.

## Recommended production gates

1. Asset approval: confirm character and environment bibles.
2. Script lock: import source screenplay and verify its hash.
3. Shot planning: enter each shot's user-authored instructions and references.
4. Single-shot test: verify prompt mapping, reference conditioning, output naming and audio.
5. Scene pilot: render a handful of consecutive shots and review continuity.
6. Batch generation: render the remaining planned shots sequentially or with explicitly configured workers.
7. Human approval: approve/reject each generated shot; queue retakes individually.
8. Film assembly: concatenate approved clips in scene/shot order, normalizing format and audio.
9. Master QC: verify target runtime, picture, sound, subtitles, credits, aspect ratio, codecs and festival rules.

## What automatic assembly does and does not do

The assembler creates a continuous MP4 in shot order. It normalizes frame rate, canvas dimensions, audio sample rate and codec compatibility. It does not add unseen shots, invent transitions, write titles, create subtitles, or fix artistic defects. Crossfades, sound design polish, colour grading and festival mastering can be added later in an NLE, but manual joining is not required.
