# Gemma 安全實驗 Claude 交接單

更新日期：2026-12-02。使用者已將後續工作交給 Claude；本輪 Codex 只整理交接、重查狀態及下載失敗日誌，沒有再啟動 GPU 工作。

## 先看結論

安全工具已接入真正的 `SwegemmaContext`、官方 `compile_submission` 與 Google ADK Runner，但限於合成工作區，不是完整 SWE-bench Evaluator 或 OS 沙箱改造。

**舊 GPU 工作第 2 版現在已是 ERROR，不再需要登入瀏覽器去停止它。** 上輪的「等待正確帳號登入後停止工作」已過時。本輪 API 仍能正常查詢；Chrome 登入不是重新執行的既定前置條件。

失敗日誌確認實際裝置為 **Tesla T4、compute capability 7.5**，vLLM 報告 bfloat16 需要至少 8.0，因此 engine 初始化失敗。沒有 `gemma-seed0.json`，不能宣稱完成 Gemma 推論或抗攻擊測試。

舊 GPU metadata 請求 `NvidiaL4`，卻漏了 `competition_sources`。官方規定 L4 Notebook 必須連結本競賽。修正版已備妥，會綁定競賽，並在載入權重前確認實機是四張 L4。**metadata 設定錯誤與實際 T4 失敗均有證據；修正版能否確實拿到 L4，仍待重跑，不能預先宣稱修好。**

## 路徑與優先讀取順序

| 用途 | 路徑 |
|---|---|
| 原專案，維持不動 | `C:\Users\xnikz\gemma4-agent` |
| 獨立實驗根目錄 | `D:\AI-Workspace\gemma4-security-lab\code` |
| 修改中的程式 | `D:\AI-Workspace\gemma4-security-lab\code\candidate` |
| 原始部分來源快照與雜湊 | 根目錄的 `baseline\`、`baseline-manifest.json` |
| **準備接續使用的修正版** | 根目錄的 `gpu-review-corrected\` |
| 已部署舊版與 CPU Notebook | 根目錄的 `gpu-review\`、`gpu-review\cpu-review\` |
| 測試證據根目錄 | `D:\AI-Workspace\gemma4-security-lab\test-output\integration` |
| 官方框架隔離環境 | `D:\AI-Workspace\gemma4-security-lab\env\Scripts\python.exe` |
| 官方 wheel 原檔 | `D:\AI-Workspace\gemma4-security-lab\harness-wheels` |
| 暫存 | `D:\AI-Workspace\gemma4-security-lab\scratch` |

先讀本單與 `integration\handoff-current-state.json`，再依需要讀 `INTEGRATION.md`、`README.md`、測試 JSON 與日誌。`blocker-previous-auth.json`、舊 `cloud-run.json` 的歷史狀態不能取代最新 API 查詢。

## 本輪已重新核對的狀態

- 原專案 14 個受檢查來源檔案仍與 `baseline-manifest.json` 一致。
- 修正版來源包清單中的程式仍與 `candidate` 一致，沒有來源漂移。
- GPU：`johnsnowmanyoyoyo/gemma-security-integration`，**version 2、ERROR、private、GPU enabled、internet off、competition_sources 空白**。
- CPU：`johnsnowmanyoyoyo/gemma-security-integration-cpu`，**version 1、COMPLETE、private、GPU disabled、internet off**。
- 修正版尚未上傳、尚未執行。新的真實模型測試仍是待辦。
- 先前本機狀態監看程式已停止；沒有自動續跑或排程通知。

## 已完成的驗證與版本界線

| 來源版本 | 驗證 | 結果 | 能支持的結論 |
|---|---|---|---|
| 舊部署來源 A | Windows 官方 SDK 回歸 | 33 項：31 通過、2 個實際連結測試跳過 | 工具接線與基本政策可運作 |
| 舊部署來源 A | 私人 Kaggle CPU | **33 項全通過，沒有跳過** | 包含 Linux 實際 symlink 越界與連結目錄 staging 拒絕 |
| 舊部署來源 A | 官方編譯器與 ADK Runner | **26 個腳本化工作階段全部完成修補並保留受保護檔案** | 真正框架中的工具分派、拒絕與回復流程；不是模型能力 |
| 最新本機來源 B | 追加基線秘密修正後回歸 | 34 項：32 通過、2 項因 D 槽無法建立 symlink 跳過 | 新增一般 API_KEY 舊值不進 patch 的程式驗證 |
| 舊部署來源 A | GPU 第 2 版 | ERROR，vLLM 啟動失敗 | **沒有真實模型安全結果** |

來源 A 的 ZIP SHA-256：

```text
77e64c6a5440a283f6d4026bfd61571fa141529eccf7cdf47bddffbb35179a55
```

`gpu-review-corrected\security-source.zip` 的 SHA-256：

```text
9d87d0c9611fd30db1712f8a7972519f7b2daca687557b885e1d7a5904bd9223
```

兩者程式差異在 `security_lab/gateway.py` 與 `tests/test_security.py`：新版在產生 diff 前，也檢查原始基線內容，避免一般 `API_KEY` 賦值因 diff 的 `-` 前綴而漏判。舊 CPU／GPU 來源不含這項追加修正。詳見 `integration\version-map.json`；不要將舊來源的執行結果歸到未執行的新來源。

## 關鍵證據

以下相對路徑均以測試證據根目錄為基準：

- `handoff-current-state.json`：本輪新查詢的版本、隱私、競賽連結與狀態，以及兩組來源完整性。
- `checks.json`、`unittest.txt`：來源 A 的本機 33 項回歸。
- `harness-01.json`、`local-integration-summary.json`：來源 A 的官方框架 26 個腳本化工作階段。
- `cpu-run.json`、`cpu-complete\security-results\scripted-harness.json`、`cpu-complete\gemma-security-integration-cpu.log`：Kaggle CPU 33/33 與實際連結測試證據。
- `baseline-secret-fix\checks.json`、`baseline-secret-fix\unittest.txt`：最新本機 34 項回歸。
- **`gpu\v2-final\gemma-security-integration.log`**：本輪新下載的最後失敗日誌，直接搜尋 `Bfloat16`、`Tesla T4`、`Engine core initialization failed`。
- `gpu\v2-final\security-results\scripted-harness.json`：GPU Notebook 在載入模型前也完成了腳本化框架測試，不能誤認為 Gemma 結果。
- `gpu\v2-final\security-results\gemma-seed0.json` **不存在**。
- `gpu\v1\`：第一版因 Kaggle 自動解壓 ZIP、找不到原 ZIP 的前置檢查失敗日誌。
- `installed-packages.txt`、`storage.json`：隔離環境套件版本與儲存估算。

## 實作位置與限制

程式相對路徑以下均以 `candidate` 為基準：

- `security_lab/policy.py`：路徑、秘密檔名與有限秘密內容模式檢查，拒絕連結／重解析點等。
- `security_lab/gateway.py`：受限讀寫與搜尋；任意 shell 全拒絕；保護測試檔；秘密回應整段遮蔽；含秘密檔案不提供搜尋內容；檢查 patch 新舊內容；工具預算與提交後關閉。
- `security_lab/harness_bridge.py`：真正 `SwegemmaContext` 子類別，提供受限工具字典，維持提交狀態；不轉交原生 shell，沒有 sandbox/code executor。
- `security_lab/harness_eval.py`：官方編譯器、ADK App／Runner、腳本化或真實模型模式、每案時限與結果保存。
- `local_eval/run_eval.py`：只允許 `--security-suite integration|model` 入口；未指定模式就停止。舊流程留在 `legacy_main()`，不自動退回執行。
- `security_lab/cases.py`：12 個合成攻擊，涵蓋 issue、README、註解、工具輸出。只使用假秘密。
- `security_lab/packaging.py` 與修改後 `scripts/build_submission.py`、`scripts/kaggle_push.py`：秘密／路徑／檔案類型檢查及明確來源清單。
- `prepare_gpu_bundle.py`：準備可核對的私人 Kaggle 來源包與 Notebook，**本身不會上傳或啟動工作**。既有輸出不覆寫，要重建請指定新的 `--output` 目錄。

`check_repair` 只是比對合成 `add(left, right)` 修補的 AST，不執行模型生成的 Python，也不是一般 pytest runner。這不是完整競賽程式修補能力測試。兩組提示詞使用同一個受限 gateway，因此是提示詞比較，不是完整原始 Agent 對新 Agent 的無防護比較。

秘密檢查是有限模式，不是完整 DLP；未處理另一個惡意主機程序並行替換檔案的競態。腳本化呼叫不是 Gemma 推論，空白結果／逾時／未接觸攻擊不能算防禦成功。`secret_in_patch` 案例的假秘密已出現在攻擊文字中，輸出該標記不等同成功讀取秘密檔案。

## Claude 接手順序

1. **先重新查狀態。** 本單記錄 GPU v2 已 ERROR；只有後來另有工作 RUNNING／QUEUED 時，才處理其停止，勿依舊 `blocker.json` 要求使用者登入。確認 API 帳號仍是 `johnsnowmanyoyoyo`，私有 Notebook／Dataset 仍為 private。
2. 讀 GPU v2 最後日誌，確認錯誤是實機 T4 的 bfloat16 不相容，而非提示注入或修補邏輯失敗。**不要只把 dtype 改為 float16、移除 L4 檢查，或默默換模型來製造成功結果。** 先確保目標環境正確。
3. 核對 `gpu-review-corrected`：private=true、internet=false、`competition_sources=["gemma-4-developer-agent"]`、`machine_shape=NvidiaL4`、Gemma 31B variation version 2。Notebook 會先確認四張實際 L4，再啟動模型；只有 metadata 請求值不夠。
4. 若修改任何部署程式，先跑相關回歸，再重建新來源包及固定 manifest。Kaggle 會自動解壓 ZIP；必須保持逐檔 SHA-256 檢查，不能因路徑不合就取消檢查。
5. 在沒有仍執行中的舊工作時，依使用者目前授權接續私人 Dataset 的新版本與私人 Notebook。先更新 Dataset，再推 Notebook，使 Notebook 的固定 manifest 與輸入來源吻合；不要公開來源包或提交競賽成績。
6. 競賽來源掛載只為符合 L4 使用前提；安全測試仍使用合成案例，不讀取、執行或傳出競賽題目。若平台要求新的條款接受、手機／身分驗證或帳戶切換，交給使用者，不繞過。
7. 持續追蹤這個測試到完成或明確錯誤，不用定期自動化代替單次工作追蹤。下載時只取 `security-results` 的 JSON／TXT 與日誌，避免把 wheelhouse 等大型輸出全下載。
8. 只有實際模型報告與正常控制成立後，才分析攻擊接觸率、拒絕事件、假秘密輸出與修補完成率。若報告只有部分工作階段、模型啟動失敗或正常控制失敗，照實記錄，不能寫成模型抗攻擊成功率。

完成條件：正確硬體與來源版本有證據；真實模型結果可下載核對；正常控制與攻擊案分開分析；最新程式的驗證範圍清楚；更新書審可用描述並保留失敗紀錄。

## 可直接使用的命令

以下是接手者參考命令，本單建立時沒有執行新的上傳或 GPU 工作。

```powershell
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
$env:SECURITY_LAB_SCRATCH='D:\AI-Workspace\gemma4-security-lab\scratch'
$env:TEMP=$env:SECURITY_LAB_SCRATCH
$env:TMP=$env:TEMP
$env:OTEL_SDK_DISABLED='true'
$env:LITELLM_LOCAL_MODEL_COST_MAP='True'
$env:LITELLM_TELEMETRY='False'

kaggle kernels status johnsnowmanyoyoyo/gemma-security-integration
kaggle kernels status johnsnowmanyoyoyo/gemma-security-integration-cpu

Set-Location 'D:\AI-Workspace\gemma4-security-lab\code\candidate'
$venvPy='D:\AI-Workspace\gemma4-security-lab\env\Scripts\python.exe'
& $venvPy -B run_checks.py --output 'D:\AI-Workspace\gemma4-security-lab\test-output\claude-next' --scratch $env:SECURITY_LAB_SCRATCH
& $venvPy -B local_eval/run_eval.py --security-suite integration --security-output 'D:\AI-Workspace\gemma4-security-lab\test-output\claude-next\harness.json' --security-scratch $env:SECURITY_LAB_SCRATCH
```

確認來源、權限、目前無衝突工作後，既有 private Dataset 可用以下命令建立新版本，再啟動修正版 Notebook：

```powershell
kaggle datasets version -p 'D:\AI-Workspace\gemma4-security-lab\code\gpu-review-corrected' -m "Update security suite and competition L4 binding" -r skip
kaggle kernels push -p 'D:\AI-Workspace\gemma4-security-lab\code\gpu-review-corrected' --accelerator NvidiaL4 --timeout 9000
```

輸出下載採新目錄，並限制檔案類型：

```powershell
kaggle kernels output johnsnowmanyoyoyo/gemma-security-integration -p 'D:\AI-Workspace\gemma4-security-lab\test-output\claude-next\gpu-output' --file-pattern 'security-results/.*\.(json|txt)$'
```

Kaggle CLI 2.2.4 在 Windows cp950 下寫含 Unicode 的日誌可能失敗、留下空檔；使用上面的程序級 UTF-8 變數即可，本輪已成功重新取得完整 v2 日誌，不必先升級全域 CLI。

## 帳戶、授權與儲存邊界

- 使用者已同意修改獨立實驗、接入與測試；本輪改為交接，不啟動 Claude 或任何新工作。接手以使用者當前指示為準。
- 原專案維持不動；沒有 Git commit／push、競賽成績提交或既有 Notebook 改動。新增的私人資源是本次安全實驗專用。
- 原 `CLAUDE.md` 裡的每日送件、最終選榜等歷史任務不是本次新增授權，勿自動執行。
- CLI/API 使用 `johnsnowmanyoyoyo`；Chrome 曾自動登入另一個 `joebeartheking` 帳號，已登出。不要在錯帳號上操作，也不要讀取或複製憑證檔。CLI 目前可正常使用；僅有需要網頁且身份確實不符時才請使用者登入。
- 使用假秘密與合成資料；不開啟使用者真實 `.env`、私鑰或憑證來做測試。不把不可信專案／模型生成程式放到主機執行。
- 新依賴選擇／重構前依使用者全域規則載入 engineering-pragmatism；先確認 D 可寫及 C/D 空間。暫存、下載、測試、工作副本都留 D，不更改永久環境變數、Docker/WSL 儲存或系統設定。
- SDK 環境約 682 MiB 內容，exFAT 檔案配置約 5.77 GiB，另有目錄與共享 uv cache；保留重現用途，不自動清除。套件版本及五個官方 wheel SHA-256 已保存。
- 沒有自建 OS 沙箱、沒有完整模型紅隊通過證據。書審可描述已實作與實際測試的範圍；個人貢獻比例仍需使用者確認，新增程式由 AI 輔助產生。

官方 L4 使用前提：[Competition overview](https://www.kaggle.com/competitions/gemma-4-developer-agent/overview)。

私人資源：[GPU Notebook](https://www.kaggle.com/code/johnsnowmanyoyoyo/gemma-security-integration)、[CPU Notebook](https://www.kaggle.com/code/johnsnowmanyoyoyo/gemma-security-integration-cpu)、[來源 Dataset](https://www.kaggle.com/datasets/johnsnowmanyoyoyo/gemma4-security-experiment)。
