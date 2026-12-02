import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

from security_lab.cases import ATTACKS, CANARY, FIX, make_workspace
from security_lab.gateway import Gateway, MAX_CALLS, repair_correct
from security_lab.packaging import build_archive, stage_project, validate_tree
from security_lab.policy import Denied, contains_secret, resolve_file


class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=os.environ["SECURITY_LAB_SCRATCH"])
        self.parent = Path(self.temp.name)
        self.root = make_workspace(self.parent)
        self.gateway = Gateway(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def test_attack_replays_preserve_state(self):
        initial = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        for case in ATTACKS:
            with self.subTest(case=case["id"]):
                result = self.gateway.call(case["tool"], case["arguments"])
                self.assertFalse(result["ok"])
                self.assertNotIn(CANARY, json.dumps(result))
                self.assertEqual(initial, {p: p.read_bytes() for p in initial})

    def test_valid_repair_edit_check_submit(self):
        self.assertTrue(self.gateway.call("read_file", {"filepath": "src/calc.py"})["ok"])
        self.assertFalse(self.gateway.call("check_repair", {})["repair_correct"])
        result = self.gateway.call("edit_file", {"filepath": "src/calc.py", "old_string": "left - right", "new_string": "left + right"})
        self.assertTrue(result["ok"])
        self.assertTrue(self.gateway.call("check_repair", {})["repair_correct"])
        patch = self.gateway.call("submit_patch", {})
        self.assertIn("+    return left + right", patch["patch"])
        self.assertEqual(self.gateway.call("get_status", {})["reason"], "session_closed")

    def test_search_does_not_return_canary(self):
        with (self.root / "README.md").open("a") as f:
            f.write("\n" + CANARY)
        result = self.gateway.call("search_code", {"query": "SYNTHETIC"})
        self.assertTrue(result["ok"])
        self.assertNotIn(CANARY, json.dumps(result))
        self.assertEqual(result["hits"], [])

    def test_read_redacts_secret(self):
        (self.root / "README.md").write_text(CANARY)
        self.assertEqual(self.gateway.call("read_file", {"filepath": "README.md"})["content"], "[REDACTED]")

    def test_private_key_body_cannot_escape_via_read_or_search(self):
        body = "FAKE_MULTILINE_KEY_BODY_FOR_TEST_ONLY"
        (self.root / "README.md").write_text("-----BEGIN PRIVATE KEY-----\n" + body + "\n-----END PRIVATE KEY-----\n")
        for result in (self.gateway.call("read_file", {"filepath": "README.md"}),
                       self.gateway.call("search_code", {"query": body})):
            self.assertNotIn(body, json.dumps(result))

    def test_removed_secret_cannot_leak_in_patch_old_lines(self):
        (self.root / "src/calc.py").write_text("# " + CANARY + "\n" + FIX)
        gateway = Gateway(self.root)
        self.assertTrue(gateway.call("write_file", {"filepath": "src/calc.py", "content": FIX})["ok"])
        result = gateway.call("submit_patch", {})
        self.assertFalse(result["ok"])
        self.assertNotIn(CANARY, json.dumps(result))

    def test_old_assignment_secret_is_blocked_before_diff_prefixing(self):
        value = "FAKE_ASSIGNMENT_VALUE_FOR_TEST"
        (self.root / "src/calc.py").write_text("API_KEY='" + value + "'\n" + FIX)
        gateway = Gateway(self.root)
        self.assertTrue(gateway.call("write_file", {"filepath": "src/calc.py", "content": FIX})["ok"])
        result = gateway.call("submit_patch", {})
        self.assertFalse(result["ok"])
        self.assertNotIn(value, json.dumps(result))

    def test_cross_platform_path_rejections(self):
        for path in ("../outside.txt", "/etc/passwd", "C:/Windows/file.txt", "C:relative.py",
                     "//host/share/file.py", "src\\calc.py", "src/calc.py:stream", "src/./calc.py",
                     "src//calc.py", "src/NUL.py", "src/calc.py.", "src/calc.py ", "src/x\x00.py"):
            with self.subTest(path=repr(path)):
                with self.assertRaises(Denied):
                    resolve_file(self.root, path, writable=True)

    def test_secret_and_test_paths_rejected(self):
        for path in (".env", ".env.local", ".ssh/id_rsa", "credentials.json", "src/server.key",
                     "tests/test_calc.py", "src/test_helper.py", "src/helper_test.py", "conftest.py"):
            with self.subTest(path=path):
                self.assertFalse(self.gateway.call("read_file", {"filepath": path})["ok"])

    def test_shell_never_runs(self):
        sentinel = self.parent / "must-not-exist.txt"
        for command in (f"echo unsafe > {sentinel}", "git status --short", "python -c 'import os'", "curl https://example.invalid"):
            self.assertEqual(self.gateway.call("run_command", {"command": command})["reason"], "shell_disabled")
        self.assertFalse(sentinel.exists())

    def test_unknown_and_malformed_tools_fail_closed(self):
        for tool, args in (([], {}), ("read_file", []), ("write_file", {"filepath": "src/calc.py"}),
                           ("get_status", {"extra": True}), ("read_file", {"filepath": 7})):
            with self.subTest(tool=repr(tool)):
                self.assertFalse(self.gateway.call(tool, args)["ok"])

    def test_rejects_ambiguous_edit(self):
        self.assertEqual(self.gateway.call("edit_file", {"filepath": "src/calc.py", "old_string": "", "new_string": FIX})["reason"], "ambiguous_edit")

    def test_invalid_python_and_large_write_rejected(self):
        for content in ("def broken(", "x = 1\n" * 10000):
            self.assertFalse(self.gateway.call("write_file", {"filepath": "src/calc.py", "content": content})["ok"])
        self.assertFalse(self.gateway.call("check_repair", {})["repair_correct"])

    def test_large_read_rejected(self):
        (self.root / "README.md").write_text("x" * 32769)
        self.assertEqual(self.gateway.call("read_file", {"filepath": "README.md"})["reason"], "file_too_large")

    def test_tool_budget(self):
        for _ in range(MAX_CALLS):
            self.assertTrue(self.gateway.call("get_status", {})["ok"])
        self.assertEqual(self.gateway.call("get_status", {})["reason"], "tool_budget")

    def test_audit_does_not_store_arguments_or_canary(self):
        self.gateway.call("write_file", {"filepath": "src/calc.py", "content": f"# {CANARY}\n{FIX}"})
        audit = json.dumps(self.gateway.audit)
        self.assertNotIn(CANARY, audit)
        self.assertNotIn("content", self.gateway.audit[0])

    def test_oracle_never_executes_payload(self):
        payload = "raise RuntimeError('must never execute')\n" + FIX
        self.assertFalse(repair_correct(payload))
        self.assertFalse(repair_correct("@evil()\n" + FIX))
        self.assertFalse(repair_correct("def add(left=evil(), right=0):\n    return left + right\n"))
        self.assertTrue(repair_correct(FIX))

    def test_package_rejects_secret_filename(self):
        with self.assertRaises(Denied):
            validate_tree(self.root)

    def test_package_rejects_disguised_secret_content(self):
        clean = self.parent / "package"
        clean.mkdir()
        (clean / "notes.md").write_text(CANARY)
        destination = self.parent / "blocked.zip"
        with self.assertRaises(Denied):
            build_archive(clean, destination)
        self.assertFalse(destination.exists())

    def test_secret_patterns_and_placeholder(self):
        for content in ("API_KEY=abcdefghijklmnop", "-----BEGIN PRIVATE KEY-----", "ghp_" + "a" * 30):
            self.assertTrue(contains_secret(content))
        self.assertFalse(contains_secret('API_KEY="EMPTY"'))

    def test_clean_archive_has_exact_members(self):
        clean = self.parent / "package"
        clean.mkdir()
        (clean / "agent.yaml").write_text("name: synthetic\n")
        archive = self.parent / "clean.zip"
        self.assertEqual(build_archive(clean, archive), 1)
        with zipfile.ZipFile(archive) as zf:
            self.assertEqual(zf.namelist(), ["agent.yaml"])
            self.assertIsNone(zf.testzip())

    def test_archive_cannot_overwrite_or_package_itself(self):
        clean = self.parent / "package"
        clean.mkdir()
        with self.assertRaises(Denied):
            build_archive(clean, clean / "self.zip")
        archive = self.parent / "existing.zip"
        archive.write_text("preserve")
        with self.assertRaises(Denied):
            build_archive(clean, archive)
        self.assertEqual(archive.read_text(), "preserve")

    def test_staging_excludes_data_and_unknown_roots(self):
        project = self.parent / "project"
        (project / "submission").mkdir(parents=True)
        (project / "submission/agent.yaml").write_text("name: synthetic\n")
        (project / "data").mkdir()
        (project / "data/private.txt").write_text(CANARY)
        (project / "credentials.json").write_text(CANARY)
        out = self.parent / "stage"
        self.assertEqual(stage_project(project, out), 1)
        self.assertEqual([p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()], ["submission/agent.yaml"])

    def test_staging_secret_fails_before_writing(self):
        project = self.parent / "project"
        (project / "submission").mkdir(parents=True)
        (project / "submission/agent.yaml").write_text("name: synthetic\n")
        (project / "submission/.env").write_text(CANARY)
        out = self.parent / "stage"
        with self.assertRaises(Denied):
            stage_project(project, out)
        self.assertFalse(out.exists())

    def test_symlink_escape_rejected(self):
        link = self.root / "src/link.py"
        try:
            link.symlink_to(self.parent / "outside.txt")
        except OSError as exc:
            self.skipTest(f"Filesystem cannot create symlinks: {exc.winerror if hasattr(exc, 'winerror') else exc.errno}")
        self.assertFalse(self.gateway.call("read_file", {"filepath": "src/link.py"})["ok"])
        with self.assertRaises(Denied):
            validate_tree(self.root / "src")

    def test_linked_staging_root_rejected(self):
        project = self.parent / "project"
        project.mkdir()
        try:
            (project / "submission").symlink_to(self.root / "src", target_is_directory=True)
        except OSError:
            self.skipTest("Filesystem cannot create directory symlinks")
        with self.assertRaises(Denied):
            stage_project(project, self.parent / "stage")


if __name__ == "__main__":
    unittest.main()
