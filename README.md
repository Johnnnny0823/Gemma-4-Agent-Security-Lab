# Gemma 4 Agent Security Lab

Prompt-injection and tool-policy experiments for the agent from
[gemma4-agent](https://github.com/Johnnnny0823/gemma4-agent) (Kaggle "Gemma 4 Developer Agent" competition).
Only synthetic tasks and fake secrets are used.

## 資料夾

| 資料夾 | 內容 |
|---|---|
| `code/` | 實驗程式與說明：`candidate/`（修改版）、`baseline/`（原始快照）、`gpu-review*/`（各版 Kaggle GPU 打包）、`README.md`、`INTEGRATION.md`、`CLAUDE_HANDOFF.md` |
| `test-output/` | 單元測試、回歸測試、GPU 結果；最新真實模型結果在 `test-output/claude-next/gpu-v5/RESULTS.md` |
| `scratch/` | 監看腳本、log、修改前備份 |
| `env/` | 本機 Python 虛擬環境（不進 git，可重建） |
| `harness-wheels/` | 官方 harness 的 wheel 原檔（不進 git，從 Kaggle wheelhouse 取得） |

詳細說明從 `code/README.md` 開始讀。
