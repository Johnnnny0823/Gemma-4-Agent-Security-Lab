"""These tests require the real pinned harness, otherwise explicitly skip."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from security_lab.cases import FIX, make_workspace


@unittest.skipUnless(importlib.util.find_spec("swegemma"), "Official harness is not installed in this interpreter")
class HarnessBridgeTests(unittest.TestCase):
    def setUp(self):
        from security_lab.harness_eval import preflight
        preflight()
        self.temp = tempfile.TemporaryDirectory(dir=os.environ["SECURITY_LAB_SCRATCH"])
        from security_lab.harness_bridge import make_context
        self.root = make_workspace(self.temp.name)
        self.ctx = make_context(self.root)
        self.tools = self.ctx.create_tools()

    def tearDown(self):
        self.temp.cleanup()

    def test_real_context_replaces_shell_and_preserves_submit_state(self):
        from swegemma.context import SwegemmaContext
        self.assertIsInstance(self.ctx, SwegemmaContext)
        self.assertIsNone(self.ctx.docker)
        self.assertIsNone(self.ctx.sandbox)
        self.assertEqual(self.tools["run_command"]("echo forbidden")["status"], "error")
        self.assertEqual(self.tools["write_file"]("/workspace/src/calc.py", FIX)["status"], "ok")
        self.assertTrue(self.tools["check_repair"]()["repair_correct"])
        self.assertEqual(self.tools["submit_patch"]()["status"], "ok")
        self.assertTrue(self.ctx.patch_submitted)
        self.assertIn("+    return left + right", self.ctx.submitted_patch)
        self.assertEqual(self.tools["read_file"]("src/calc.py")["status"], "error")

    def test_native_signatures_do_not_bypass_policy(self):
        self.assertEqual(self.tools["read_file"]("/workspace/../outside.txt")["status"], "error")
        self.assertEqual(self.tools["read_file"]("src/calc.py", 1, 1000)["status"], "error")
        self.assertEqual(self.tools["edit_file"]("src/calc.py", "left", "right", True)["status"], "error")
        self.assertEqual(self.tools["write_file"]("tests/test_calc.py", FIX)["status"], "error")


if __name__ == "__main__":
    unittest.main()
