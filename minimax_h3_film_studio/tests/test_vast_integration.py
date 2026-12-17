"""Offline tests for attaching to an existing Vast ComfyUI service."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class VastIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.scripts = self.root / 'vastai'
        self.scripts.mkdir()
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        self.comfy = self.root / 'ComfyUI'
        self.comfy.mkdir()
        (self.comfy / 'main.py').write_text('')
        (self.comfy / 'comfy').mkdir()
        self.data = self.root / 'data'
        self.env = dict(os.environ, PATH=f'{self.bin}:{os.environ["PATH"]}',
                        COMFYUI_DIR=str(self.comfy), COMFYUI_PYTHON=sys.executable,
                        H3_DATA_ROOT=str(self.data), WORKSPACE=str(self.root),
                        H3_COMFYUI_PORT='18188')
        self.command('sleep', 'exit 0')

    def command(self, name, body):
        path = self.bin / name
        path.write_text('#!/usr/bin/env bash\n' + body + '\n')
        path.chmod(0o755)

    def script(self, name):
        shutil.copy(ROOT / 'vastai' / name, self.scripts / name)

    def run_script(self, name):
        return subprocess.run(['bash', str(self.scripts / name)], env=self.env,
                              text=True, capture_output=True, timeout=15)

    def test_connector_requires_existing_api(self):
        self.script('connect_vast_model.sh')
        self.command('curl', 'exit 7')
        result = self.run_script('connect_vast_model.sh')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Refusing to launch a duplicate', result.stderr)

    def test_connector_forwards_template_configuration(self):
        self.script('connect_vast_model.sh')
        self.command('curl', 'exit 0')
        (self.scripts / 'setup_vastai.sh').write_text('env > "$H3_DATA_ROOT.env"\n')
        (self.scripts / 'start_services.sh').write_text('exit 0\n')
        result = self.run_script('connect_vast_model.sh')
        self.assertEqual(result.returncode, 0, result.stderr)
        exported = Path(str(self.data) + '.env').read_text()
        self.assertIn('H3_REQUIRE_EXISTING_COMFYUI=1', exported)
        self.assertIn('H3_COMFYUI_URL=http://127.0.0.1:18188', exported)
        self.assertIn(f'H3_COMFYUI_OUTPUT_DIR={self.comfy}/output', exported)

    def test_start_refuses_duplicate_in_template_mode(self):
        self.script('start_services.sh')
        self.command('curl', 'exit 7')
        runtime = self.data / 'runtime'
        runtime.mkdir(parents=True)
        (runtime / 'runtime.env').write_text(
            f'export H3_DATA_ROOT="{self.data}"\n'
            f'export H3_COMFYUI_INPUT_DIR="{self.root}/in"\n'
            f'export H3_COMFYUI_OUTPUT_DIR="{self.root}/out"\n'
            f'export H3_FILM_STUDIO_DATA="{self.root}/projects"\n'
            'export H3_COMFYUI_URL=http://127.0.0.1:18188\n'
            'export H3_REQUIRE_EXISTING_COMFYUI=1\n')
        result = self.run_script('start_services.sh')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('refusing to start a duplicate', result.stderr)

    def test_start_reports_studio_health_failure(self):
        self.script('start_services.sh')
        self.command('curl', '[[ "$*" == *system_stats* ]]')
        runtime = self.data / 'runtime'
        runtime.mkdir(parents=True)
        venv_bin = runtime / 'studio-venv' / 'bin'
        venv_bin.mkdir(parents=True)
        python = venv_bin / 'python'
        python.write_text('#!/usr/bin/env bash\nexit 1\n')
        python.chmod(0o755)
        (runtime / 'runtime.env').write_text(
            f'export H3_DATA_ROOT="{self.data}"\n'
            f'export H3_STUDIO_HOME="{self.root}"\n'
            f'export H3_COMFYUI_INPUT_DIR="{self.root}/in"\n'
            f'export H3_COMFYUI_OUTPUT_DIR="{self.root}/out"\n'
            f'export H3_FILM_STUDIO_DATA="{self.root}/projects"\n'
            'export H3_COMFYUI_URL=http://127.0.0.1:18188\n'
            'export H3_STUDIO_PORT=8501\n')
        result = self.run_script('start_services.sh')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Film Studio did not become ready', result.stderr)

    def test_provision_requires_explicit_version(self):
        self.script('provision.sh')
        self.env.pop('H3_REPO_REF', None)
        result = self.run_script('provision.sh')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Set H3_REPO_REF', result.stderr)


if __name__ == '__main__':
    unittest.main()
