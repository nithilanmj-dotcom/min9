import tempfile
import unittest
from pathlib import Path

from studio.core import ProjectStore, build_h3_prompt, h3_frame_count, h3_actual_seconds
from studio.comfy_client import ComfyError, make_workflow, scan_for_non_h3_video_models


class CoreTests(unittest.TestCase):
    def test_h3_frame_grid(self):
        self.assertEqual(h3_frame_count(5, 24), 124)
        self.assertEqual(h3_frame_count(10, 24), 243)
        self.assertEqual(h3_frame_count(15, 24), 362)
        self.assertAlmostEqual(h3_actual_seconds(10, 24), 10.125)

    def test_dialogue_is_passed_through_exactly(self):
        exact = "Don't move! It's behind you..."
        prompt = build_h3_prompt({"dialogue": exact, "action": "Turn around."})
        self.assertIn(exact, prompt)
        self.assertIn("DO NOT PARAPHRASE", prompt)

    def test_script_is_stored_byte_for_byte_and_hash_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ProjectStore(Path(tmp) / "projects")
            p = store.create_project("My Test Film", 20)
            original = b"FADE IN:\r\nA character enters.\r\n"
            store.import_script(p, "script.txt", original)
            saved = p / "script" / "script.txt"
            self.assertEqual(saved.read_bytes(), original)
            self.assertTrue(store.verify_script_unchanged(p))

    def test_shot_gets_h3_frame_plan_and_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ProjectStore(Path(tmp) / "projects")
            p = store.create_project("Film", 1)
            shot = store.add_shot(p, {
                "scene_number": 1, "shot_number": 1, "target_seconds": 10,
                "dialogue": "Exact line.", "action": "User-authored action."
            })
            self.assertEqual(shot["shot_id"], "SC001_SH001")
            self.assertEqual(shot["planned_frames"], 243)
            self.assertIn("Exact line.", shot["h3_prompt"])

    def test_non_h3_video_model_is_flagged(self):
        workflow = {"1": {"class_type": "WanVideoSampler", "inputs": {}}}
        self.assertTrue(scan_for_non_h3_video_models(workflow))

    def test_h3_workflow_prompt_filename_and_frames_are_mapped(self):
        workflow = {
            "1": {"class_type": "CLIPTextEncode", "inputs": {"text": "old prompt"}},
            "2": {"class_type": "SaveVideo", "inputs": {"filename_prefix": "old"}},
            "3": {"class_type": "ReferenceToVideo", "inputs": {"length": 125}},
            "4": {"class_type": "LoadImage", "inputs": {"image": "ref.png"}},
        }
        binding = {
            "prompt_bindings": [{"node_id": "1", "input_name": "text"}],
            "filename_binding": {"node_id": "2", "input_name": "filename_prefix"},
            "duration_binding": {"node_id": "3", "input_name": "length", "value_mode": "planned_frames"},
            "reference_bindings": [{"asset_id": "ASSET1", "node_id": "4", "input_name": "image"}],
        }
        shot = {"shot_id": "SC001_SH001", "h3_prompt": "new prompt", "planned_frames": 243,
                "target_seconds": 10, "versions": []}
        result = make_workflow(workflow, binding, shot, "proj", {"ASSET1": "studio/ref.png"})
        self.assertEqual(result["1"]["inputs"]["text"], "new prompt")
        self.assertIn("SC001_SH001", result["2"]["inputs"]["filename_prefix"])
        self.assertEqual(result["3"]["inputs"]["length"], 243)
        self.assertEqual(result["4"]["inputs"]["image"], "studio/ref.png")

    def test_lora_mapping_sets_loader_and_adds_trigger(self):
        workflow = {
            "1": {"class_type": "CLIPTextEncode", "inputs": {"text": "old prompt"}},
            "2": {"class_type": "SaveVideo", "inputs": {"filename_prefix": "old"}},
            "3": {"class_type": "ReferenceToVideo", "inputs": {"length": 125}},
            "4": {"class_type": "LoraLoaderModelOnly", "inputs": {
                "lora_name": "old.safetensors", "strength_model": 0.5, "model": ["5", 0]
            }},
        }
        binding = {
            "prompt_bindings": [{"node_id": "1", "input_name": "text"}],
            "filename_binding": {"node_id": "2", "input_name": "filename_prefix"},
            "duration_binding": {"node_id": "3", "input_name": "length", "value_mode": "planned_frames"},
            "lora_bindings": [{
                "enabled": True, "node_id": "4", "name_input": "lora_name",
                "strength_input": "strength_model", "model_file": "3d_style.safetensors",
                "strength": 0.4, "trigger": "3dsrx"
            }]
        }
        shot = {"shot_id": "SC001_SH001", "h3_prompt": "new prompt", "planned_frames": 243,
                "target_seconds": 10, "versions": []}
        result = make_workflow(workflow, binding, shot, "proj")
        self.assertEqual(result["4"]["inputs"]["lora_name"], "3d_style.safetensors")
        self.assertEqual(result["4"]["inputs"]["strength_model"], 0.4)
        self.assertIn("3dsrx", result["1"]["inputs"]["text"])

    def test_connected_prompt_input_is_not_overwritten(self):
        workflow = {"1": {"class_type": "CLIPTextEncode", "inputs": {"text": ["9", 0]}}}
        binding = {"prompt_bindings": [{"node_id": "1", "input_name": "text"}]}
        with self.assertRaises(ComfyError):
            make_workflow(workflow, binding, {"h3_prompt": "hello", "shot_id": "SC001_SH001"}, "proj")

    def test_uploaded_bible_text_is_saved_and_used_for_shot(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ProjectStore(Path(tmp) / "projects")
            p = store.create_project("Asset Test", 1)
            rec = store.add_asset(p, "character_bible.txt", b"Arjun wears a red scarf.", "character", "Arjun bible")
            self.assertTrue((p / "asset_text" / f"{rec['asset_id']}.txt").is_file())
            shot = store.add_shot(p, {"scene_number": 1, "shot_number": 1, "target_seconds": 10,
                                      "asset_ids": [rec["asset_id"]], "action": "Arjun turns."})
            self.assertIn("Arjun wears a red scarf.", shot["h3_prompt"])

    def test_workflow_requires_real_bindings(self):
        workflow = {"1": {"class_type": "Text", "inputs": {"text": "old"}}}
        with self.assertRaises(ComfyError):
            make_workflow(workflow, {"prompt_bindings": [{"node_id": "1", "input_name": "text"}]},
                          {"h3_prompt": "new", "shot_id": "SC001_SH001"}, "proj")


if __name__ == "__main__":
    unittest.main()
