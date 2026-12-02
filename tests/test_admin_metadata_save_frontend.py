import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node") or str(
    Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node"
)


class AdminMetadataSaveFrontendTests(unittest.TestCase):
    def test_taxonomy_refresh_and_save_outcomes(self):
        result = subprocess.run(
            [NODE, "tests/admin_metadata_save_frontend.cjs"],
            cwd=ROOT, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
