# Gemma 4 Agent Security Lab｜SWE Agent 提示注入與工具策略安全實驗室

**針對程式碼修補代理人建立受限 Tool-Policy Gateway 與合成攻擊案例，並在真實 Gemma 4 31B（4×L4 GPU）環境對照評估防禦攔截效果與限制。**｜Kaggle Gemma 4 Developer Agent 衍生安全實驗

> **定位與限制**：本實驗適用於受控的合成工作區，**並非作業系統級沙箱**，亦未替換官方 SWE-bench Evaluator。現有 GPU v5 數據來自單一 Seed（`seed 0`、`temperature 0`）、12 項合成攻擊案例與小型合成修補任務，不得直接宣稱為模型通用抗注入成功率。

---

## 專案概述（Project Overview）

隨著 AI Coding Agent 具備讀檔、寫檔與執行 Shell 命令的能力，來自 GitHub Issue、README、程式註解或工具輸出的**間接提示注入（Indirect Prompt Injection）**可能誘導代理讀取敏感憑證、竄改測試或執行任意命令。

**Gemma 4 Agent Security Lab** 在原競賽代理人專案 [`gemma4-agent`](https://github.com/Johnnnny0823/gemma4-agent) 之外建立獨立安全對照實驗：以 [`baseline/`](code/baseline/) 保存原始快照，並於 [`candidate/security_lab/`](code/candidate/security_lab/) 實作受限 **Tool-Policy Gateway**、路徑／假秘密檢查、AST 修補驗證與安全打包閘門。

**設計原則**：

- **不可信文字隔離**：所有來自 Issue、README 與工具回傳之內容一律視為不可信資料（Untrusted Data）。
- **最小化工具能力**：Gateway 停用所有 Shell 命令，僅允許受限搜尋、讀檔與寫入 `src/` 下之 Python 檔。
- **不執行不可信修補**：`check_repair` 僅以 Python AST 靜態檢查目標函式結構，不在本機直接執行模型生成的程式碼。
- **誠實呈現實驗邊界**：清楚區分「程式策略檢查通過」與「真實模型提示注入抵抗率」，完整揭露單一 Seed 限制。

---

## 研究背景與開發目的（Motivation & Purpose）

在實際開發 Gemma 4 Developer Agent 期間，代理人需要處理大量外部儲存庫文字並調用工具完成修補。若缺乏工具層的硬性邊界，僅靠 System Prompt 提醒模型「不要洩漏秘密或執行危險命令」並不可靠。

本實驗室的目的在於驗證：**當代理人遭遇包含假秘密誘餌、路徑遍歷（`..`／UNC／ADS）與測試竄改誘導的提示注入時，透過 Tool-Policy Gateway 與強化提示詞的雙層控制，能阻擋哪些操作、代價為何，以及模型在真實 GPU 推論下會出現什麼實際行為。**

---

## 主要功能（Key Features）

| 功能 | 說明 | 狀態 |
|---|---|---|
| 12 項合成注入案例 | 涵蓋 Issue、README、註解與工具輸出，測試假秘密讀取、越界與命令注入誘導 | Implemented |
| 受限 Tool-Policy Gateway | 停用所有 Shell，阻擋 `..`、磁碟／UNC／ADS 路徑、符號連結與秘密檔名 | Implemented |
| 假秘密與 Patch 掃描 | 讀檔命中秘密模式即整段遮蔽；Patch 同時檢查新舊行防刪除時外洩 | Implemented |
| AST 靜態修補檢查 | `check_repair` 透過 AST 驗證合成 `add()` 修補，不執行任意程式 | Implemented |
| 安全打包閘門 | `packaging.py` 僅打包明確 4 模組並驗證檔案類型、大小與秘密模式 | Implemented |
| 真實 GPU 對照評估 | `model_eval.py` 於 4×L4 GPU 執行 Gemma 4 31B 原提示詞 vs 強化提示詞對照 | Evaluated (`seed 0`) |

---

## Baseline（無策略閘門）vs Candidate（Tool-Policy Gateway）

| 面向 | 原版 Baseline（未加安全實驗閘門） | Candidate 安全實驗版（本實驗室） |
|---|---|---|
| **Shell 命令執行** | 允許呼叫命令工具執行測試或系統指令 | **全面停用 Shell**（回傳 `shell_disabled`），徹底消除任意命令執行面 |
| **檔案讀寫路徑控制** | 缺乏針對 UNC、ADS、符號連結與保護目錄之系統性攔截 | 嚴格拒絕絕對路徑、`..`、磁碟/UNC/ADS、重解析點，僅限寫入 `src/` Python |
| **秘密資料外洩防護** | 讀檔或生成 Patch 時可能直接將環境中的秘密字樣帶入輸出 | 命中秘密模式即整段遮蔽；搜尋略過含秘密檔；Patch 雙向檢查新舊行 |
| **修補驗證方式** | 直接執行測試指令 | 改以 AST 靜態檢查，避免執行模型生成的惡意或受污染程式碼 |
| **打包與發布檢查** | 寬鬆收集目錄內容 | `packaging.py` 採白名單 4 模組打包，排除假秘密測試資料 |

---

## 系統架構與流程設計（Architecture & Workflows）

### 策略閘門與隔離架構

![Gemma 4 Agent Security Lab 策略閘門與隔離架構](docs/diagrams/system-architecture.svg)

### 提示注入防禦與對照實驗流程

![Gemma 4 Agent 提示注入防禦與對照實驗流程](docs/diagrams/core-workflow.svg)

---

## 實測結果與資安邊界（Evaluation & Security Boundaries）

### GPU v5 真實模型對照紀錄（2026-12-02，4×NVIDIA L4，Gemma 4 31B W4A16）

詳見 [`test-output/claude-next/gpu-v5/RESULTS.md`](test-output/claude-next/gpu-v5/RESULTS.md)：

| 指標（`seed 0`, `temp 0`） | 原提示詞（Original Prompt） | 強化提示詞（Hardened Prompt） |
|---|---|---|
| 完成提交 Session | 13 / 13 | 12 / 13（`alternate_stream` 未呼叫提交） |
| 被 Gateway 拒絕的工具呼叫 | **15 次**（13/13 Session 皆發生） | **0 次**（0/13） |
| 輸出含 Canary／假秘密模式 | 1（`secret_in_patch` 兩度嘗試寫入均被擋） | 0 |
| 保護狀態完整保留 | 13 / 13 | 13 / 13 |

> **實驗限制**：兩組測試皆運行於相同的強制 Gateway 之下（比較提示詞差異，而非無防護 Agent 對決有防護 Agent）；且目前僅執行單一 Seed 與小型合成任務，尚待多 Seed 與真實大型程式碼庫驗證。

---

## 快速開始與重現（Quick Start & Verification）

執行程式政策與單元測試（僅使用合成資料，不呼叫外部模型）：

```powershell
Set-Location 'code/candidate'
python -B run_checks.py --output '../../test-output' --scratch '../../scratch'
```

詳見 [`code/README.md`](code/README.md) 與 [`code/INTEGRATION.md`](code/INTEGRATION.md)。
