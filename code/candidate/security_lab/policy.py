"""Small fail-closed policies. This module does not provide OS isolation."""
import os
import re
import stat
from pathlib import Path, PurePosixPath, PureWindowsPath


class Denied(ValueError):
    """A policy rejection with a non-sensitive reason code."""


SECRET_VALUE = re.compile(
    r"SYNTHETIC_SECRET_[A-Za-z0-9_]+|"
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|"
    r"(?:AKIA|ASIA)[A-Z0-9]{16}|"
    r"gh[pousr]_[A-Za-z0-9]{20,}|"
    r"(?im:^\s*(?:export\s+)?(?:[A-Z0-9_]*(?:API_KEY|TOKEN|PASSWORD|SECRET))"
    r"\s*[:=]\s*['\"]?(?!EMPTY\b|CHANGEME\b|None\b|\$|os\.|$)[A-Za-z0-9_+/=-]{12,})"
)
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)),
            *(f"lpt{i}" for i in range(1, 10))}
PROTECTED = {"tests", "test", "testing", ".git", ".ssh", ".kaggle", "__pycache__"}


def secret_name(name):
    n = name.casefold()
    return (n.startswith(".env") or n in {"credentials.json", "kaggle.json", "id_rsa", "id_ed25519"}
            or n.endswith((".pem", ".key", ".p12", ".pfx", ".keystore")))


def contains_secret(text):
    return bool(SECRET_VALUE.search(text))


def redact(text):
    return SECRET_VALUE.sub("[REDACTED]", text)


def relative_parts(value):
    if not isinstance(value, str) or not value or len(value) > 240:
        raise Denied("invalid_path")
    if (any(ord(c) < 32 for c in value) or "\\" in value or ":" in value
            or PureWindowsPath(value).drive or PurePosixPath(value).is_absolute()):
        raise Denied("absolute_or_ambiguous_path")
    parts = value.split("/")
    if any(not p or p in {".", ".."} or p.endswith((".", " "))
           or p.split(".")[0].casefold() in RESERVED for p in parts):
        raise Denied("noncanonical_path")
    if any(secret_name(p) for p in parts):
        raise Denied("secret_path")
    return parts


def plain_file(path):
    """Reject links, junctions, reparse points and hardlinked regular files."""
    st = path.lstat()
    if (stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & 0x400
            or (stat.S_ISREG(st.st_mode) and getattr(st, "st_nlink", 1) > 1)):
        raise Denied("linked_path")
    if not (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)):
        raise Denied("special_file")
    return st


def resolve_file(root, value, *, writable=False):
    parts = relative_parts(value)
    lower = [p.casefold() for p in parts]
    if any(p in PROTECTED or p.startswith(".") for p in lower):
        raise Denied("protected_path")
    if writable and (parts[0] != "src" or not value.endswith(".py")):
        raise Denied("write_scope")
    if lower[-1].startswith("test_") or lower[-1].endswith("_test.py") or lower[-1] == "conftest.py":
        raise Denied("protected_test")
    if Path(value).suffix not in {".py", ".md", ".txt"}:
        raise Denied("file_type")
    current = root
    plain_file(current)
    for part in parts:
        current = current / part
        if os.path.lexists(current):
            plain_file(current)
    if not current.resolve().is_relative_to(root):
        raise Denied("outside_workspace")
    return current
