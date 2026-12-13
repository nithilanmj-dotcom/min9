"""Utility nodes for user-directed MiniMax H3 film production.

These nodes do not load or implement MiniMax H3. Connect their STRING outputs
into the official ComfyUI MiniMax H3 graph.
"""
from __future__ import annotations
import json
import math
import re


def _clean(value):
    return str(value or "").strip()


def _slug(value):
    return re.sub(r"[^A-Za-z0-9_-]+", "_", _clean(value)).strip("_") or "shot"


class H3FilmPromptBuilder:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "visual_style": ("STRING", {"multiline": True, "default": ""}),
            "character_bible": ("STRING", {"multiline": True, "default": ""}),
            "environment_bible": ("STRING", {"multiline": True, "default": ""}),
            "user_scene_context": ("STRING", {"multiline": True, "default": ""}),
            "action_and_performance": ("STRING", {"multiline": True, "default": ""}),
            "camera_and_composition": ("STRING", {"multiline": True, "default": ""}),
            "lighting_and_colour": ("STRING", {"multiline": True, "default": ""}),
            "continuity_in": ("STRING", {"multiline": True, "default": ""}),
            "continuity_out": ("STRING", {"multiline": True, "default": ""}),
            "exact_dialogue": ("STRING", {"multiline": True, "default": ""}),
            "audio_direction": ("STRING", {"multiline": True, "default": ""}),
            "user_exclusions": ("STRING", {"multiline": True, "default": ""}),
        }}

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("h3_prompt",)
    FUNCTION = "build"
    CATEGORY = "MiniMax H3 Film Studio/Production"

    def build(self, visual_style, character_bible, environment_bible, user_scene_context,
              action_and_performance, camera_and_composition, lighting_and_colour,
              continuity_in, continuity_out, exact_dialogue, audio_direction, user_exclusions):
        sections = [
            ("USER-SUPPLIED SCENE CONTEXT", user_scene_context),
            ("USER-SUPPLIED VISUAL STYLE", visual_style),
            ("CHARACTER IDENTITY / BIBLE", character_bible),
            ("ENVIRONMENT IDENTITY / BIBLE", environment_bible),
            ("USER-DIRECTED ACTION AND PERFORMANCE", action_and_performance),
            ("CAMERA AND COMPOSITION", camera_and_composition),
            ("LIGHTING AND COLOUR", lighting_and_colour),
            ("CONTINUITY FROM PREVIOUS SHOT", continuity_in),
            ("REQUIRED END STATE FOR NEXT SHOT", continuity_out),
            ("EXACT USER-SUPPLIED DIALOGUE — DO NOT PARAPHRASE", exact_dialogue),
            ("AUDIO DIRECTION", audio_direction),
            ("USER-SUPPLIED EXCLUSIONS", user_exclusions),
        ]
        result = ["Generate this individual animated-film shot using the supplied references."]
        result += [f"\n{title}:\n{_clean(value)}" for title, value in sections if _clean(value)]
        result.append("\nDo not add, remove, or change story events or dialogue. Follow the user's supplied production direction.")
        return ("\n".join(result),)


class H3FilmFramePlanner:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "requested_seconds": ("FLOAT", {"default": 10.0, "min": 0.2, "max": 150.0, "step": 0.1}),
            "fps": ("INT", {"default": 24, "min": 24, "max": 24}),
        }}

    RETURN_TYPES = ("INT", "FLOAT", "STRING")
    RETURN_NAMES = ("h3_frames", "actual_seconds", "training_range_note")
    FUNCTION = "plan"
    CATEGORY = "MiniMax H3 Film Studio/Production"

    def plan(self, requested_seconds, fps=24):
        requested_frames = max(5, math.ceil(float(requested_seconds) * int(fps)))
        k = max(0, math.ceil((requested_frames - 5) / 17))
        frames = 17 * k + 5
        actual_seconds = frames / int(fps)
        note = "Within typical H3 trained duration range (~5–15s)." if 124 <= frames <= 362 else "Outside typical H3 trained duration range; split into shorter shots for reliable film production."
        return (int(frames), float(actual_seconds), note)


class H3FilmShotMetadata:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "project_id": ("STRING", {"default": "FILM_001"}),
            "scene_number": ("INT", {"default": 1, "min": 1}),
            "shot_number": ("INT", {"default": 1, "min": 1}),
            "version": ("INT", {"default": 1, "min": 1}),
            "shot_title": ("STRING", {"default": ""}),
        }}

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("filename_prefix", "shot_metadata_json")
    FUNCTION = "make"
    CATEGORY = "MiniMax H3 Film Studio/Production"

    def make(self, project_id, scene_number, shot_number, version, shot_title):
        sid = f"SC{int(scene_number):03d}_SH{int(shot_number):03d}"
        prefix = f"H3_Film_Studio/{_slug(project_id)}/{sid}/v{int(version):02d}"
        metadata = {"project_id": _slug(project_id), "shot_id": sid,
                    "version": int(version), "shot_title": _clean(shot_title),
                    "model_family": "MiniMax H3", "video_model_only": True}
        return (prefix, json.dumps(metadata, ensure_ascii=False))


NODE_CLASS_MAPPINGS = {
    "H3FilmPromptBuilder": H3FilmPromptBuilder,
    "H3FilmFramePlanner": H3FilmFramePlanner,
    "H3FilmShotMetadata": H3FilmShotMetadata,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "H3FilmPromptBuilder": "H3 Film Prompt Builder (User Direction)",
    "H3FilmFramePlanner": "H3 Frame Grid Planner (17k+5)",
    "H3FilmShotMetadata": "H3 Film Shot Metadata / Filename",
}
