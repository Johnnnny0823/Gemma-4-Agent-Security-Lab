"""Exercise the modified staging entrypoint without invoking Kaggle."""
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class StagingEntrypointTests(unittest.TestCase):
    def test_entrypoint_uses_policy_without_upload(self):
        path = Path(__file__).resolve().parents[1] / "scripts/kaggle_push.py"
        spec = importlib.util.spec_from_file_location("candidate_staging", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory(dir=os.environ["SECURITY_LAB_SCRATCH"]) as tmp:
            root = Path(tmp)
            project = root / "project"
            (project / "submission").mkdir(parents=True)
            (project / "submission/agent.yaml").write_text("name: synthetic\n")
            (project / "data").mkdir()
            (project / "data/private.txt").write_text("not for staging")
            with patch.object(module, "ROOT", project), patch.object(module, "STAGE", root / "stage"), \
                    patch.object(module.subprocess, "run", side_effect=AssertionError("No external commands allowed")):
                out = module.stage_dataset("synthetic-local-only")
                self.assertTrue((out / "submission/agent.yaml").exists())
                self.assertFalse((out / "data").exists())
                self.assertEqual(json.loads((out / "dataset-metadata.json").read_text())["id"], "synthetic-local-only/gemma4-agent-code")
                with self.assertRaises(FileExistsError):
                    module.stage_dataset("synthetic-local-only")
                self.assertTrue((out / "submission/agent.yaml").exists())


if __name__ == "__main__":
    unittest.main()
