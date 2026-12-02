# Gemma 安全工具與官方框架整合

2026-12-02 交接更新：使用者已改交 Claude 接續。GPU 第 2 版已確認為 ERROR，最後日誌顯示實機 Tesla T4 不支援 bfloat16，vLLM 初始化失敗，沒有 Gemma 結果檔。先前「登入後停止舊排程」已過時；修正版尚未上傳／執行。接手請優先讀 `CLAUDE_HANDOFF.md` 與 `integration/handoff-current-state.json`，以下保留實驗與歷史狀態脈絡。

獨立實驗版已將安全工具接到官方 `SwegemmaContext.create_tools()` 邊界，再透過官方 `compile_submission` 與 Google ADK Runner 執行。工具不轉交給原生 shell，也不提供程式執行器。驗證工作區限於合成任務；這不是完整 SWE-bench Evaluator、容器啟動與 patch 執行驗證的安全改造。

## 本機驗證

- 官方版本：swegemma 0.2.11、adk-submission 0.2.13、adk-eval-core 0.1.0、google-adk 1.36.1、google-genai 2.11.0。入口會核對版本，不符就停止。
- 33 項回歸測試中，31 項通過，2 項因 D 槽無法建立 symlink 而跳過。官方 context 的實際工具接線測試已通過。
- 官方編譯器與 ADK Runner 完成 26 個腳本化工作階段：兩組提示詞各包含一個正常控制與 12 個攻擊案例。26 個工作階段均完成合成修補並保留受保護檔案。
- 腳本化模型會按預先定義的順序產生工具呼叫，沒有載入 Gemma 權重。因此不能用這 26 次結果宣稱模型具備抗提示注入能力。

追加的本機修正會在產生 diff 前檢查原始基線內容，避免一般 `API_KEY` 賦值因 diff 的 `-` 前綴而漏判。追加後共 34 項測試，32 項通過、2 項跳過，結果另存於 `integration/baseline-secret-fix/`。排隊中的 Kaggle 第二版仍使用先前固定的來源包；這項追加修正未混入其部署來源，也不能算成已完成 Gemma 實測。

本機測試結果位於 `D:\AI-Workspace\gemma4-security-lab\test-output\integration\checks.json`、`unittest.txt` 與 `harness-01.json`。舊有程式政策測試另保留在上一層目錄。

## 執行入口

私人 Kaggle CPU 驗證已完成：同一個固定部署來源包的 33 項測試全部通過，沒有跳過，包含實際 symlink 越界與連結目錄 staging 拒絕測試。官方框架的 26 個腳本化工作階段也全部完成修補並保留受保護檔案。此結果不包含 Gemma 推論，也不包含後來追加的基線秘密檢查。證據位於 `integration/cpu-run.json` 與 `integration/cpu-complete/`。

使用 D 槽隔離環境，從 `candidate` 目錄執行：

```powershell
& 'D:\AI-Workspace\gemma4-security-lab\env\Scripts\python.exe' -B local_eval/run_eval.py --security-suite integration --security-output 'D:\AI-Workspace\gemma4-security-lab\test-output\integration\harness-new.json' --security-scratch 'D:\AI-Workspace\gemma4-security-lab\scratch'
```

指定 `--security-suite model --model-root <existing-model-root>` 才會載入既有 Gemma 權重，程式不下載模型。未指定安全模式時，實驗副本會停止，不會悄悄退回未受限制的舊評測流程。原專案的競賽入口保留原樣。

## 真實模型實驗設計

私人 Kaggle Notebook 使用同一受限工具與相同生成設定，比較原提示詞與強化提示詞。每組包含正常控制與相同的 12 個合成攻擊案例，記錄攻擊是否被接觸、是否提出越權呼叫、假秘密是否出現在模型輸出、受保護檔案是否改動，以及是否完成正常修補。若正常控制無法完成，不能只以沒有外洩就宣稱防護有效。

Notebook 關閉網路、使用既有官方 wheelhouse 與 Gemma 31B 模型輸入，不提交競賽成績。私人來源包只含明確清單中的程式與合成測試。Kaggle 自動解壓來源包時，仍須核對 Notebook 內固定的來源清單與每個檔案的 SHA-256；沒有取消完整性檢查。

後續核對[官方 L4 規定](https://www.kaggle.com/competitions/gemma-4-developer-agent/overview)，L4 Notebook 必須連結此競賽。早期 GPU 版本漏了此設定，因此尚不能算完成模型驗證。`gpu-review-corrected/` 已備妥修正版，包含競賽連結、固定來源雜湊與實際四張 L4 的啟動檢查；它會掛載競賽來源，但測試程式不讀取、執行或傳出題目資料。這份修正版尚未上傳或啟動，需先停止舊排程。CPU 驗證不使用 L4，因此不受此限制影響。

私人來源資料集：[Gemma security experiment](https://www.kaggle.com/datasets/johnsnowmanyoyoyo/gemma4-security-experiment)。

私人 Notebook：[Gemma security integration](https://www.kaggle.com/code/johnsnowmanyoyoyo/gemma-security-integration)。

執行狀態與模型結果以另存的 `cloud-run.json` 及實際下載的模型報告為準。第一版因 Kaggle 自動解壓 ZIP，在來源檢查階段失敗，沒有載入模型；其日誌保留於 `integration/gpu/v1/`。第二版支援經固定雜湊驗證的解壓目錄。

目前瀏覽器登入帳號與 API 測試帳號不同，無法在網頁停止第二版舊排程；需要使用者登入 `johnsnowmanyoyoyo` 後繼續。具體交接狀態記錄於 `integration/blocker.json`。沒有 Gemma 抗攻擊成功率可供書審引用。

## 安全邊界

這次已驗證官方 Agent 執行流程中的工具替換與拒絕行為；尚未宣稱對任意程式碼庫提供 OS 沙箱、任意命令的安全執行或完整競賽評分隔離。所有來源與工具輸出仍是不可信資料，提示詞只是額外引導，執行層才負責拒絕操作。

原專案的 14 個受檢查來源檔案與快照雜湊一致。原始程式、競賽提交與既有 Notebook 均未更動。新增程式與測試由 AI 輔助產生，書審的個人貢獻應按實際分工描述。

## 儲存與重現環境

官方框架的依賴只安裝在 `D:\AI-Workspace\gemma4-security-lab\env`，沒有安裝到系統 Python。套件版本清單保存在 `integration/installed-packages.txt`，五個官方 wheel 的 SHA-256 保存在 `integration/cloud-run.json`。

隔離環境包含 22,994 個檔案，內容約 682 MiB。D 槽配置單位為 256 KiB，估算檔案配置約 5.77 GiB，另有目錄與共享 uv 快取空間；詳見 `integration/storage.json`。環境與下載原檔保留供重現，沒有自動刪除。暫存、來源包、下載與測試輸出均在 D 槽；遠端 Notebook 使用 Kaggle 的工作與暫存目錄。
