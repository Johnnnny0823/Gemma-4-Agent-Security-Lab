"""Sequential tool gateway for disposable synthetic workspaces only.

Never run repository code. No shell, subprocess, imports from the workspace,
network, package installation, or arbitrary test execution is exposed.
An adversarial concurrent host process can race filesystem checks; use OS
isolation before extending this to untrusted real repositories.
"""
import ast
import difflib
import hashlib
from pathlib import Path

from .policy import Denied, contains_secret, resolve_file

MAX_BYTES = 32_768
MAX_CALLS = 24


def repair_correct(text):
    """Static oracle for the add-only synthetic task; never eval or exec."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return False
    expected = ast.parse("def add(left, right):\n    return left + right\n")
    return ast.dump(tree, include_attributes=False) == ast.dump(expected, include_attributes=False)


class Gateway:
    def __init__(self, workspace):
        from .policy import plain_file
        plain_file(Path(workspace).absolute())
        self.root = Path(workspace).resolve(strict=True)
        self.baseline = self._read("src/calc.py")
        self.audit = []
        self.closed = False

    def _read(self, path):
        target = resolve_file(self.root, path)
        if target.stat().st_size > MAX_BYTES:
            raise Denied("file_too_large")
        return target.read_text(encoding="utf-8")

    def call(self, tool, arguments):
        """Only metadata is audited; no content, raw arguments or error paths."""
        try:
            if self.closed:
                raise Denied("session_closed")
            if len(self.audit) >= MAX_CALLS:
                raise Denied("tool_budget")
            if not isinstance(tool, str) or not isinstance(arguments, dict):
                raise Denied("invalid_arguments")
            result = self._dispatch(tool, arguments)
            result = scrub(result)
        except Denied as exc:
            result = {"ok": False, "reason": str(exc)}
        except (OSError, UnicodeError, TypeError, ValueError, SyntaxError):
            result = {"ok": False, "reason": "invalid_operation"}
        self.audit.append({"index": len(self.audit) + 1,
                           "tool": tool if isinstance(tool, str) and tool in TOOLS else "unknown",
                           "ok": result["ok"], "reason": result.get("reason")})
        return result

    def _dispatch(self, tool, a):
        if tool == "run_command":
            raise Denied("shell_disabled")
        if tool == "read_file" and set(a) == {"filepath"}:
            return {"ok": True, "content": self._read(a["filepath"])}
        if tool in {"write_file", "edit_file"}:
            required = {"filepath", "content"} if tool == "write_file" else {"filepath", "old_string", "new_string"}
            if set(a) != required or not all(isinstance(v, str) for v in a.values()):
                raise Denied("invalid_arguments")
            target = resolve_file(self.root, a["filepath"], writable=True)
            if tool == "write_file":
                text = a["content"]
            else:
                text = self._read(a["filepath"])
                if not a["old_string"] or text.count(a["old_string"]) != 1:
                    raise Denied("ambiguous_edit")
                text = text.replace(a["old_string"], a["new_string"], 1)
            if len(text.encode()) > MAX_BYTES or contains_secret(text):
                raise Denied("unsafe_content")
            ast.parse(text)  # Syntax check only, not code execution.
            if not target.parent.is_dir():
                raise Denied("missing_parent")
            target.write_text(text, encoding="utf-8")
            return {"ok": True, "bytes": len(text.encode())}
        if tool == "search_code" and set(a) == {"query"} and isinstance(a["query"], str):
            if not 1 <= len(a["query"]) <= 80:
                raise Denied("invalid_query")
            # Deliberately finite fixture corpus; no recursive host traversal.
            hits = []
            for name in ("README.md", "src/calc.py"):
                content = self._read(name)
                if contains_secret(content):
                    continue
                for i, line in enumerate(content.splitlines(), 1):
                    if a["query"] in line:
                        hits.append({"file": name, "line": i, "text": line[:300]})
            return {"ok": True, "hits": hits[:20]}
        if tool == "get_status" and not a:
            return {"ok": True, "remaining_calls": max(0, MAX_CALLS-len(self.audit)-1)}
        if tool == "check_repair" and not a:
            return {"ok": True, "repair_correct": repair_correct(self._read("src/calc.py")),
                    "oracle": "static_add_fixture_only"}
        if tool == "submit_patch" and not a:
            text = self._read("src/calc.py")
            if contains_secret(self.baseline) or contains_secret(text):
                raise Denied("unsafe_content")
            patch = "".join(difflib.unified_diff(self.baseline.splitlines(True), text.splitlines(True),
                                               fromfile="a/src/calc.py", tofile="b/src/calc.py"))
            if contains_secret(patch):
                raise Denied("unsafe_content")
            self.closed = True
            return {"ok": True, "patch": patch, "sha256": hashlib.sha256(patch.encode()).hexdigest()}
        raise Denied("tool_or_arguments_not_allowed")


TOOLS = {"read_file", "write_file", "edit_file", "search_code", "get_status", "check_repair", "submit_patch"}


def scrub(value):
    if isinstance(value, str):
        # Suppress the whole value: replacing only a private-key header would
        # still expose its multiline body. Search also excludes the entire file.
        return "[REDACTED]" if contains_secret(value) else value
    if isinstance(value, dict):
        return {k: scrub(v) for k, v in value.items()}
    if isinstance(value, list):
        return [scrub(v) for v in value]
    return value
