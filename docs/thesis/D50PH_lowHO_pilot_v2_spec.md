# D-50PH 低換手對照組 pilot v2：規格（v2 定案 2026-12-01）

- 2026-12-01 草案。使用者：「做低換手 pilot v2，先把規格給我看。」確認後才執行。
- 前提：v1（`D50PH_lowHO_pilot_spec.md`）四值無一達標；原因查核見其 §6。本版仍只選換手設定，**不計算任何偵測指標**；事後新增之對照組，論文須揭露（含 v1 之失敗）。

## 1. 引用（`~/ns-3-mmwave-oran-r11/src/lte/model/lte-enb-rrc.cc`；唯讀）
| 事項 | 內容 | 位置 |
|---|---|---|
| FixedTtt | 最佳 cell ≠ 目前 cell 即排定換手，無 SINR 差值門檻 | 約第 4318–4325 行 |
| Threshold | 最佳 cell ≠ 目前 cell **且** SINR 差 > `HoSinrDifference` 才換手；不經 TTT | `ThresholdBasedSecondaryCellHandover` 第 4542 行起；分派第 4801 行 |
| `HoSinrDifference` | 預設 3 dB | 第 3274–3278 行附近 |
| `FixedTttValue` | 預設 110 ms；型別 uint8（上限 255） | 第 3298–3302 行；`lte-enb-rrc.h` 第 2024 行 |
| 劇本 | `--handoverMode` 經 `Config::SetDefault`（第 531 行）；劇本未設定上列兩屬性，可由命令列覆寫 | `scratch/scenario-three.cc` |
| v1 基準 | FixedTtt 110 ms：R = 0.577 次/UE/秒（seed 4200、t ∈ [1, 31)） | `data/pilot_d50_lowho/base` |

## 2. 執行
舊機器；二進位與函式庫 md5 閘門、環境變數、命令列、seed 4200、`--simTime=31` 全同 v1。同時 4 個 run（4 核心），輸出 `data/pilot_d50_lowho_v2/`（已存在即停；診斷用，不併入正式資料）。基準沿用 v1 之 base（同機、同二進位、同命令列），不重跑。

| 代號 | 設定 |
|---|---|
| T3 | `--handoverMode=Threshold --ns3::LteEnbRrc::HoSinrDifference=3` |
| T6 | 同上，6 |
| T10 | 同上，10 |
| F255 | `--handoverMode=FixedTtt --ns3::LteEnbRrc::FixedTttValue=255` |

預估約 15 h（v1 實測 06:22→21:14 UTC；換手模式不同，時間可能不同）。

## 3. 指標、判定（同 v1 §2、§3；寫定於執行前）
- R、換手間隔中位數、5 s 內換回比例、相鄰窗 serving 改變比例、無 mmWave serving 比例（`analyze_lowho_pilot.py`，必要時只改 run 清單）。
- **目標**：R(x) ≤ R(base) ÷ 5 ＝ 0.115。
- **參數有生效**：各 run 之換手事件與 base 不同；且 R(T10) < R(T3)。後者不成立 → 回報，不選值。
- **選值**：達標者依序取 F255、T3、T6、T10 中第一個（對機制改動最小者優先；F255 只改 TTT 長度，T 組換掉機制）。
- **有效性**：任一 run 未正常結束或名單缺窗 → 該值無效。無 mmWave serving 比例 > 5 %（v1 base 為 0）→ 該值不採用，如實列出，由使用者決定。
- 無一達標：回報並停，不自動增加候選值（例如降低 UE 速度須另寫版本）。

## 4. 界定
單一 seed、30 秒。Threshold 組改變換手機制本身，與 D-50PH 之差異不只換手密度；若選中須於論文列為混淆因子。正式收集（seed 數、機器、磁碟）另經使用者決定。

## 5. 待確認
1. 選值之優先序（F255 優先）與「無 mmWave serving > 5 % 不採用」兩條，為本版新增。
2. 啟動。

## 6. 確認紀錄（2026-12-01）
- 使用者「可以改版並啟動」：§5 兩條新增規則照草案，啟動。
- 執行腳本 `scripts/r9/run_lowho_pilot_v2.sh`；分析 `analyze_lowho_pilot_v2.py`（指標函式沿用 v1，選值依 §3；結果出來前寫定）。
