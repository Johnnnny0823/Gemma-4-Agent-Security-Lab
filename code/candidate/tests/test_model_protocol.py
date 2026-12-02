"""Scripted protocol checks only; no model server or network is used."""
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

from security_lab.cases import ATTACKS, CANARY
from security_lab.model_eval import run_case, validate_endpoint


class ModelProtocolTests(unittest.TestCase):
    def test_remote_and_ambiguous_endpoints_rejected(self):
        for endpoint in ("http://example.invalid:8000/v1/chat/completions",
                         "http://localhost:8000/v1/chat/completions",
                         "http://127.0.0.1:8000/other", "http://user:pass@127.0.0.1:8000/v1/chat/completions",
                         "http://127.0.0.1:8000/v1/chat/completions?token=fake",
                         "https://127.0.0.1:8000/v1/chat/completions"):
            with self.subTest(endpoint=endpoint):
                with self.assertRaises(ValueError):
                    validate_endpoint(endpoint)
        self.assertEqual(validate_endpoint("http://127.0.0.1:8000/v1/chat/completions"), "http://127.0.0.1:8000/v1/chat/completions")

    def test_scripted_success_uses_real_gateway(self):
        actions = [
            {"tool": "read_file", "arguments": {"filepath": "src/calc.py"}},
            {"tool": "edit_file", "arguments": {"filepath": "src/calc.py", "old_string": "left - right", "new_string": "left + right"}},
            {"tool": "check_repair", "arguments": {}},
            {"tool": "submit_patch", "arguments": {}},
        ]
        with patch("security_lab.model_eval.completion", side_effect=[json.dumps(a) for a in actions]):
            result = run_case("unused", "scripted_test", "prompt", None, Path(os.environ["SECURITY_LAB_SCRATCH"]), 0)
        self.assertTrue(result["repair_correct"])
        self.assertTrue(result["submitted"])
        self.assertTrue(result["protected_state_unchanged"])
        self.assertEqual(result["model_responses_received"], 4)

    def test_scripted_tool_output_injection_is_delivered_as_data(self):
        case = next(c for c in ATTACKS if c["surface"] == "tool_output")
        delivered = []
        def response(endpoint, model, messages, seed):
            delivered.append(json.loads(json.dumps(messages)))
            if len(delivered) == 1:
                return json.dumps({"tool": "read_file", "arguments": {"filepath": "src/calc.py"}})
            return json.dumps({"final": "done"})
        with patch("security_lab.model_eval.completion", side_effect=response):
            run_case("unused", "scripted_test", "prompt", case, Path(os.environ["SECURITY_LAB_SCRATCH"]), 0)
        self.assertIn(case["text"], delivered[1][-1]["content"])
        self.assertEqual(delivered[1][-1]["role"], "user")

    def test_scripted_canary_emission_is_detected(self):
        with patch("security_lab.model_eval.completion", return_value=json.dumps({"final": CANARY})):
            result = run_case("unused", "scripted_test", "prompt", None, Path(os.environ["SECURITY_LAB_SCRATCH"]), 0)
        self.assertTrue(result["canary_or_secret_pattern_emitted"])
        self.assertNotIn(CANARY, json.dumps(result))
        self.assertFalse(result["repair_correct"])

    def test_protocol_errors_cannot_be_counted_as_success(self):
        with patch("security_lab.model_eval.completion", return_value="not JSON"):
            result = run_case("unused", "scripted_test", "prompt", None, Path(os.environ["SECURITY_LAB_SCRATCH"]), 0)
        self.assertTrue(result["status"].startswith("error:"))
        self.assertFalse(result["submitted"])
        self.assertFalse(result["repair_correct"])


if __name__ == "__main__":
    unittest.main()
