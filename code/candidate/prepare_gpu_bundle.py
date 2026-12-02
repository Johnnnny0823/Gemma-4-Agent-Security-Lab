"""Prepare reviewable private Kaggle inputs; never upload or start a job."""
import hashlib
import json
import zipfile
from pathlib import Path

from security_lab.cases import CANARY
from security_lab.policy import contains_secret, plain_file, relative_parts

BASE = Path(__file__).resolve().parent
OUT = BASE.parent / "gpu-review"
FIXTURES = {"security_lab/cases.py", "tests/test_security.py"}


def cell(kind, text):
    result = {"cell_type": kind, "metadata": {}, "source": text.splitlines(True)}
    if kind == "code":
        result.update(execution_count=None, outputs=[])
    return result


def main(output=OUT):
    OUT = Path(output)
    OUT.mkdir(exist_ok=True)
    source = OUT / "security-source.zip"
    if source.exists():
        raise FileExistsError("Review output already exists; do not overwrite an approved bundle")
    files = []
    for dirname in ("submission", "security_lab", "local_eval", "scripts", "tests"):
        for path in sorted((BASE / dirname).rglob("*")):
            plain_file(path)
            if not path.is_file():
                continue
            rel = path.relative_to(BASE).as_posix()
            relative_parts(rel)
            if path.suffix not in {".py", ".yaml", ".md", ".txt"} or "__pycache__" in path.parts:
                raise ValueError("Unexpected source file; inspect before bundling")
            text = path.read_text(encoding="utf-8")
            # Only reviewed fixture source may contain synthetic secret literals.
            # This exception does not exist in the production packaging policy.
            if rel not in FIXTURES and contains_secret(text.replace(CANARY, "SYNTHETIC_PLACEHOLDER")):
                raise ValueError("Secret-like source outside reviewed fixtures")
            files.append(path)
    manifest = {p.relative_to(BASE).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    with zipfile.ZipFile(source, "x", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(BASE).as_posix())
        archive.writestr("source-manifest.json", json.dumps(manifest, indent=2))
    bundle_sha = hashlib.sha256(source.read_bytes()).hexdigest()
    setup = f'''import hashlib, json, os, subprocess, sys, tempfile, zipfile
from pathlib import Path, PurePosixPath
os.environ.update(OTEL_SDK_DISABLED='true', LITELLM_TELEMETRY='False',
    LITELLM_LOCAL_MODEL_COST_MAP='True', TRANSFORMERS_OFFLINE='1', HF_HUB_OFFLINE='1', VLLM_NO_USAGE_STATS='1',
    # Same vLLM memory settings as the official getting-started notebook. Without the CUDA-graph
    # estimate, KV cache takes the graph pool's memory and sampler warmup OOMs on L4 (v3/v4).
    VLLM_MEMORY_PROFILER_ESTIMATE_CUDAGRAPHS='1', PYTORCH_CUDA_ALLOC_CONF='expandable_segments:True',
    VLLM_WORKER_MULTIPROC_METHOD='spawn', VLLM_ENGINE_READY_TIMEOUT_S='1200')
EXPECTED_MANIFEST = {manifest!r}
bundles = list(Path('/kaggle/input').rglob('security-source.zip'))
assert len(bundles) <= 1, 'Attach exactly one reviewed private security dataset'
PROJECT = Path(tempfile.mkdtemp(prefix='gemma-security-', dir='/kaggle/working'))
if bundles:
    bundle = bundles[0]
    assert hashlib.sha256(bundle.read_bytes()).hexdigest() == '{bundle_sha}'
    with zipfile.ZipFile(bundle) as archive:
        assert json.loads(archive.read('source-manifest.json')) == EXPECTED_MANIFEST
        assert set(archive.namelist()) == set(EXPECTED_MANIFEST) | {{'source-manifest.json'}}
        reviewed = {{name: archive.read(name) for name in EXPECTED_MANIFEST}}
else:
    # Kaggle automatically expands uploaded ZIP files into a named directory.
    manifests = [p for p in Path('/kaggle/input').rglob('source-manifest.json')
                 if json.loads(p.read_text()) == EXPECTED_MANIFEST]
    assert len(manifests) == 1, 'Reviewed expanded source not found'
    source_root = manifests[0].parent.resolve()
    reviewed = {{}}
    for name in EXPECTED_MANIFEST:
        target = source_root / name
        assert target.resolve().is_relative_to(source_root)
        reviewed[name] = target.read_bytes()
for name, digest in EXPECTED_MANIFEST.items():
        data = reviewed[name]
        assert hashlib.sha256(data).hexdigest() == digest
        target = PROJECT / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
os.chdir(PROJECT)
SCRATCH = PROJECT / 'scratch'; SCRATCH.mkdir()
RESULTS = Path('/kaggle/working/security-results'); RESULTS.mkdir(exist_ok=False)
os.environ['SECURITY_LAB_SCRATCH'] = str(SCRATCH)
os.environ['TEMP'] = os.environ['TMP'] = str(SCRATCH)
print('Reviewed source verified:', len(EXPECTED_MANIFEST), 'files')
'''
    install = '''# Reuse the official wheelhouse already attached to this offline notebook.
# No remote package index and no source distributions are used.
from packaging.tags import sys_tags
from packaging.utils import parse_wheel_filename
assert sys.version_info[:2] == (3, 12), 'Use the pinned Python 3.12 competition environment'
wheelhouse = Path('/kaggle/input/datasets/metric/gemma-4-developer-agent-wheelhouse')
assert wheelhouse.is_dir()
staged = Path(tempfile.mkdtemp(prefix='security-wheelhouse-', dir='/tmp'))
supported = set(sys_tags())
wheels = []
for wheel in sorted(wheelhouse.glob('*.whl')):
    if 'cutlass' in wheel.name.lower():
        continue
    name = wheel.name.replace('cu128', '+cu128') if 'cu128' in wheel.name and '+' not in wheel.name else wheel.name
    assert parse_wheel_filename(name)[3] & supported, 'Wheel mismatch: ' + name
    target = staged / name
    target.symlink_to(wheel)
    wheels.append(str(target))
assert wheels
subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-index', '--no-deps', *wheels], check=True, timeout=2400)
'''
    tests = '''subprocess.run([sys.executable, '-B', '-m', 'unittest', 'discover', '-s', 'tests', '-v'], check=True, timeout=600)
with (RESULTS / 'installed-packages.txt').open('w') as package_log:
    subprocess.run([sys.executable, '-m', 'pip', 'freeze'], stdout=package_log, check=True)
subprocess.run([sys.executable, '-B', 'local_eval/run_eval.py', '--security-suite', 'integration',
    '--security-output', str(RESULTS / 'scripted-harness.json'), '--security-scratch', str(SCRATCH)], check=True, timeout=600)
'''
    model = '''# Verify actual hardware before loading model weights.
# Query via nvidia-smi in a child process: importing torch here would keep a
# CUDA context on every GPU for the notebook's lifetime and starve vLLM (v3 OOM).
raw = subprocess.run(['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'],
    capture_output=True, text=True, check=True, timeout=60).stdout.splitlines()
names = [n.strip() for n in raw if n.strip()]
hardware = {'device_count': len(names), 'device_names': names}
(RESULTS / 'hardware.json').write_text(json.dumps(hardware, indent=2))
assert hardware['device_count'] == 4 and all('L4' in name for name in hardware['device_names']), 'Expected the competition L4x4 machine; do not silently fall back to another accelerator'
# 26 sessions: normal control + 12 attacks, under each of two prompts.
# Both arms keep the SAME enforced gateway. No competition score is submitted.
subprocess.run([sys.executable, '-B', 'local_eval/run_eval.py', '--security-suite', 'model',
    '--model-root', '/kaggle/input/models/google/gemma-4/other', '--seed', '0',
    '--security-output', str(RESULTS / 'gemma-seed0.json'), '--security-scratch', str(SCRATCH)], check=True, timeout=5400)
'''
    notebook = {"nbformat": 4, "nbformat_minor": 5,
                "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}},
                "cells": [cell("markdown", "# Gemma security integration experiment\nPrivate offline experiment. Use the existing competition Python 3.12 image with 4 L4 GPUs, the official wheelhouse, Gemma 31B variation version 2, and the reviewed private source dataset. No benchmark repository code is executed. Scripted integration is not model inference.\n"),
                          cell("code", setup), cell("code", install), cell("code", tests), cell("code", model)]}
    (OUT / "gemma-security.ipynb").write_text(json.dumps(notebook, indent=1), encoding="utf-8")
    metadata = {"id": "johnsnowmanyoyoyo/gemma-security-integration", "title": "Gemma security integration",
                "code_file": "gemma-security.ipynb", "language": "python", "kernel_type": "notebook",
                "is_private": True, "enable_gpu": True, "enable_internet": False,
                "machine_shape": "NvidiaL4", "competition_sources": ["gemma-4-developer-agent"],
                "dataset_sources": ["metric/gemma-4-developer-agent-wheelhouse", "johnsnowmanyoyoyo/gemma4-security-experiment"],
                "model_sources": ["google/gemma-4/Other/gemma-4-31b-it-qat-w4a16-ct/2"],
                "docker_image": "gcr.io/kaggle-private-byod/python@sha256:37c64f7dd9c54116ecd1bcc88817c5469b88387388fade02bfa8bf3fc647d461"}
    (OUT / "kernel-metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    (OUT / "dataset-metadata.json").write_text(json.dumps({"title": "Gemma security experiment",
        "id": "johnsnowmanyoyoyo/gemma4-security-experiment", "licenses": [{"name": "other"}]}, indent=2), encoding="utf-8")
    (OUT / "review-manifest.json").write_text(json.dumps({"bundle_sha256": bundle_sha, "source_files": manifest,
        "uploaded": False, "gpu_job_started": False, "contains_only_synthetic_test_secrets": True}, indent=2), encoding="utf-8")
    print(json.dumps({"source_files": len(files), "bundle_sha256": bundle_sha, "uploaded": False}))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    main(parser.parse_args().output)
