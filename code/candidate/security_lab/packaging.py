"""Fail closed before writing a local archive or staging source files."""
import argparse
import os
import zipfile
from pathlib import Path

from .policy import Denied, contains_secret, plain_file, relative_parts, secret_name

EXTENSIONS = {".py", ".yaml", ".yml", ".md", ".txt", ".json", ".ipynb"}
SOURCE_DIRS = ("submission", "scripts", "local_eval", "notebooks", "security_lab")
MAX_FILE = 2 * 1024**2
MAX_TOTAL = 16 * 1024**2


def validate_tree(root, *, include=None):
    plain_file(Path(root).absolute())
    root = Path(root).resolve(strict=True)
    plain_file(root)
    files, total = [], 0
    for directory, dirs, names in os.walk(root, followlinks=False):
        if include is not None:
            dirs[:] = []
            names = [name for name in names if name in include]
        for name in dirs + names:
            p = Path(directory) / name
            relative_parts(p.relative_to(root).as_posix())
            st = plain_file(p)
            if secret_name(name):
                raise Denied("secret_filename")
            if p.is_dir():
                if name.startswith(".") or name == "__pycache__":
                    raise Denied("hidden_or_cache_directory")
                continue
            if p.suffix.lower() not in EXTENSIONS:
                raise Denied("unapproved_package_type")
            total += st.st_size
            if st.st_size > MAX_FILE or total > MAX_TOTAL or len(files) >= 500:
                raise Denied("package_size")
            if contains_secret(p.read_text(encoding="utf-8")):
                raise Denied("secret_content")
            files.append(p)
    return sorted(files)


def stage_project(root, destination):
    root, destination = Path(root).resolve(strict=True), Path(destination)
    if destination.exists():
        raise Denied("destination_exists")
    # Explicit source roots: no data, baseline, experiments, logs or credentials.
    selected = []
    for name in SOURCE_DIRS:
        source = root / name
        if os.path.lexists(source):
            runtime = {"__init__.py", "policy.py", "packaging.py", "gateway.py"} if name == "security_lab" else None
            selected.extend(validate_tree(source, include=runtime))
    if not selected:
        raise Denied("empty_source")
    # Validation completes before any output is written.
    for p in selected:
        out = destination / p.relative_to(root)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(p.read_bytes())
    return len(selected)


def build_archive(root, destination):
    root, destination = Path(root).resolve(strict=True), Path(destination).absolute()
    if destination.is_relative_to(root) or destination.exists():
        raise Denied("invalid_archive_destination")
    files = validate_tree(root)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "x", zipfile.ZIP_DEFLATED) as zf:
        for p in files:
            zf.write(p, p.relative_to(root).as_posix())
    return len(files)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("destination", type=Path)
    args = ap.parse_args()
    print(f"Packaged {build_archive(args.source, args.destination)} reviewed files")


if __name__ == "__main__":
    main()
