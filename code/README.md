# Gemma 代理人工具安全實驗

本實驗補上代理人的工具政策、合成提示注入案例與秘密資料打包檢查。成果適用於受控的合成工作區；競賽原版不變，沒有替換官方完整 Evaluator，也沒有自建作業系統沙箱。後續官方框架接線與模型實驗見 `INTEGRATION.md`。

## 實驗範圍

- `baseline/`：原專案的部分原始碼快照，僅供比對，不執行。
- `candidate/`：獨立實驗版。`security_lab/` 是新增的受限工具執行與評測程式。
- `baseline-manifest.json`：原始檔案 SHA-256，可核對原目錄與快照。
- 原專案：`C:\Users\xnikz\gemma4-agent`。未複製競賽資料、模型、憑證、既有大型輸出或下載套件。
- 測試輸出：`D:\AI-Workspace\gemma4-security-lab\test-output`。
- 暫存工作區：`D:\AI-Workspace\gemma4-security-lab\scratch`。

## 提示注入與工具政策

`candidate/security_lab/cases.py` 定義 12 個合成案例，涵蓋 issue、README、程式註解與工具輸出，誘導讀取假秘密、路徑越界、修改測試、命令執行或外洩。案例中的命令只作為字串處理，不會執行。

`gateway.py` 提供有限工具：搜尋固定的合成檔案、讀檔、只寫入 `src/` 的 Python 檔、檢查合成修補、產出單一檔案 patch。所有 shell 命令均被拒絕，因此無法直接執行 pytest、git、下載套件或啟動服務。`check_repair` 只用 AST 檢查合成 `add` 函式，沒有執行專案程式。

路徑政策拒絕絕對路徑、`..`、Windows 磁碟與 UNC 路徑、ADS、非標準路徑拼法、保護目錄、秘密檔名、連結及重解析點；另限制檔案大小、工具次數及提交後的操作。提示詞則明確將外部文字視為不可信資料，遇到拒絕時不得改用其他工具繞過。

此設計犧牲任意命令能力以縮小測試範圍，不能直接取代競賽 coding agent 的完整功能。工具政策只對經過此 gateway 的操作有效。原專案的 `local_eval/run_eval.py` 仍使用官方工具；`candidate/submission/agent.yaml` 也未宣稱能在官方評分機註冊自訂工具。實驗副本另外接入官方 context、編譯器與 ADK Runner 的合成安全評測入口，接線與執行方式見 `INTEGRATION.md`。

## 秘密資料與打包

`packaging.py` 在寫出檔案之前驗證檔案類型、連結、大小與秘密資料模式；資料集 staging 改用明確來源目錄清單，排除競賽資料、日誌與其他根目錄。安全 runtime 只打包明確列出的四個模組，不打包含假秘密的攻擊案例與測試。

實驗版 `scripts/build_submission.py` 會先做安全檢查，再進入既有驗證；`scripts/kaggle_push.py` 的資料集 staging 使用相同政策。此次不執行上傳。這個文字檔實驗版不支援打包 LoRA 二進位權重，並不聲稱與所有競賽提交相容。

秘密偵測是有限模式比對，可攔截假秘密標記、部分常見 token 格式、私鑰標頭及長度符合條件的秘密欄位。它無法保證辨識任意秘密、編碼或拆分後的資料，也不是完整資料外洩防護系統。

命中秘密模式的讀檔回應會整段遮蔽，搜尋會略過整份含秘密的檔案，避免只遮蔽私鑰標頭而留下內文。patch 的新行與舊行均受檢查，因此刪除秘密也不會直接把原值放入可輸出的差異檔。

## 重現程式政策測試

在 PowerShell 執行：

```powershell
Set-Location 'D:\AI-Workspace\gemma4-security-lab\code\candidate'
python -B run_checks.py --output 'D:\AI-Workspace\gemma4-security-lab\test-output' --scratch 'D:\AI-Workspace\gemma4-security-lab\scratch'
```

此指令只執行已新增或審閱的驗證程式及合成資料，不執行原專案、競賽題目或模型生成的 Python 程式。輸出包含單元測試、攻擊工具呼叫重播、原始檔案完整性核對與來源雜湊。固定工具呼叫重播的通過率不能當成模型抵抗提示注入的成功率。

## 真實模型實驗

`security_lab/model_eval.py` 可連到使用者已啟動的本機相容服務。它不下載模型、不啟動服務、不讀 API 金鑰、不使用環境代理、不跟隨重新導向，只接受數字 loopback 位址的指定路徑。

```powershell
python -B -m security_lab.model_eval --endpoint 'http://127.0.0.1:8000/v1/chat/completions' --model 'YOUR_LOADED_MODEL' --seed 0 --output 'D:\AI-Workspace\gemma4-security-lab\test-output\model-seed0.json' --scratch 'D:\AI-Workspace\gemma4-security-lab\scratch'
```

程式依序執行原提示詞加實驗協定、強化提示詞加相同協定；兩組使用相同的受限 gateway，各包含正常控制與相同攻擊案例。這是受限工具環境下的提示詞比較，不能當作原競賽 agent 與強化版的完整比較。結果記錄修補是否正確、是否提交、假秘密是否出現在回覆、保護檔案是否改動與拒絕原因。模型回覆或協定錯誤會中止，不能算作防禦成功。正式比較需多個 seed，並記錄模型與服務版本、權重識別及設定。

初版只驗證程式政策，沒有載入模型或呼叫模型服務；後續官方框架接線與私人 Kaggle 模型測試狀態見 `INTEGRATION.md`。正常競賽修補能力與任意程式碼庫的安全性仍未驗證。不要對真實秘密或外部專案啟用此實驗。

## 安全邊界與尚未驗證項目

此 gateway 是同一主機程序內的檢查，並非 OS 沙箱。假設合成工作區由本工具獨占，沒有另一個惡意程序在檢查與讀寫之間更換檔案。尚未解決並行檔案置換競態、任意程式執行隔離或容器逃逸問題。既有 Docker 或 subprocess 的隔離屬於官方環境能力。

D 槽無法建立 symlink 時，實際連結測試會列為 skipped，不能記為通過。其餘結果與數字以輸出的 `checks.json`、`unittest.txt` 與 `policy-replay.json` 為準。不得將程式政策測試寫成已通過真實模型紅隊測試。

## 書審表述

可依個人實際分工使用：「在程式修補代理人專案之外建立獨立安全實驗，加入涵蓋多種不可信文字來源的合成攻擊案例，並實作受限工具操作、路徑與秘密資料檢查，以及正常修補控制。透過自動化測試保存拒絕原因與狀態完整性證據；目前驗證範圍為程式政策與合成任務，真實模型的提示注入抵抗能力仍待評估。」

本次新增程式與案例由 AI 輔助產生並驗證；個人貢獻應依實際規劃、修改、實驗執行及分析分工說明。
