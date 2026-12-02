#!/bin/bash
export PYTHONIOENCODING=utf-8 PYTHONUTF8=1
K=johnsnowmanyoyoyo/gemma-security-integration
OUT='D:\AI-Workspace\gemma4-security-lab\test-output\claude-next\gpu-v3'
for i in $(seq 1 60); do
  s=$(kaggle kernels status $K 2>&1 | tail -1)
  echo "$(date -u +%TZ) $s"
  case "$s" in *COMPLETE*|*ERROR*|*CANCEL*) break;; esac
  sleep 300
done
sleep 30
kaggle kernels output $K -p "$OUT" --file-pattern 'security-results/.*\.(json|txt)$|.*\.log$' 2>&1 | tail -5
echo WATCH DONE
