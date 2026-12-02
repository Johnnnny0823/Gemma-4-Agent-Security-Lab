# GPU v4 (2026-12-02) diagnosis

- Kernel v4: bundle `gpu-review-nvsmi` (bundle sha256 95cf976a...; 28 source files identical to gpu-review-corrected; only the notebook hardware check changed from torch to nvidia-smi).
- hardware.json: 4x NVIDIA L4 (OK). scripted-harness.json present. **No gemma-seed0.json -> no model results.**
- Same failure as v3: `CUDA out of memory occurred when warming up sampler with 256 dummy requests` at 07:44:40, then ServerStartupError (not healthy within 1200s). The torch-context hypothesis was wrong.
- vLLM's own log: "Available KV cache memory: 12.67 GiB", "CUDA graph pool memory: 2.03 GiB", and it advises `VLLM_MEMORY_PROFILER_ESTIMATE_CUDAGRAPHS=1` to account for CUDA graph memory during KV cache allocation.
- Difference from the working competition eval notebook (`gemma4-agent/notebooks/kaggle_local_eval.ipynb`, copied from the official host notebook): it sets these env vars before starting vLLM, the security notebook does not:
  - `VLLM_MEMORY_PROFILER_ESTIMATE_CUDAGRAPHS=1`
  - `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`
  - `VLLM_WORKER_MULTIPROC_METHOD=spawn`, `VLLM_ENGINE_READY_TIMEOUT_S=1200`
- Proposed fix (not applied): add the same env vars to the setup cell. No dtype/model/L4 check/gpu_memory_utilization change.
