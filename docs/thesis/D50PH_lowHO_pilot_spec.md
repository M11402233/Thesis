# D-50PH 低換手對照組：31 秒試跑規格

- v1（2026-11-30，使用者決定「用 31 秒短跑確認參數有生效，並只看換手統計選值。目標先寫定」）。**本檔寫定於任何試跑執行之前。**
- **事後新增之對照組**：寫定時已看過 D-50PH 之偵測結果與其換手密度（8 seed：0.43–0.56 次/UE/秒、全體換手間隔中位數 0.75 s、約 50 % 於 5 s 內換回原 cell、相鄰窗 serving cell 改變 23–31 %）。論文須揭露。
- 目的：降低換手密度，用以分辨第四章之限制（D1 可評估性、S_i 對調低方向、名單 hold 損失、D2 等待）是否受高頻換手影響。**試跑不計算任何偵測指標。**

## 1. 執行
- 舊機器（Xeon Silver 4110，4 核心）；r11 二進位 `bed17a3a…` 與函式庫 md5 同 `scripts/r9/run_d50_pilot.sh` 之清單（不符即停）。
- 環境與命令列同 D-50PH（`ZT_R7_S2=1`、`ZT_R10_RETX_TAG=1`；`--totalUes=50 --e2nrEnabled=true --handoverMode=FixedTtt --configuration=1 --minSpeed=3 --maxSpeed=10 --indicationPeriodicity=1.0 --heuristicType=-1`），`--simTime=31`、`--RngRun=4200`。
- 四個 run 只差一個參數：base（不帶參數，預設 `HoSinrDifference`＝3 dB）、`--ns3::LteEnbRrc::HoSinrDifference=` 6、10、15。`FixedTtt` 值 110 ms 不改。不重新編譯。
- 腳本 `scripts/r9/run_lowho_pilot.sh`；輸出 `data/pilot_d50_lowho/`（已存在即停），診斷用，不併入正式資料。

- 執行紀錄：2026-11-30 06:21 UTC 第一次啟動因函式庫路徑（RUNPATH 指向新機器路徑）0 秒結束、無模擬輸出（`data/pilot_d50_lowho_failed_libpath/`）；加 `LD_LIBRARY_PATH`（同 `collect_ds12_r11.sh`）後重啟。判定條件未改。

## 2. 指標（只用換手事件與連線名單；時間取 t ∈ [1, 31) s）
- R：成功換手（`EnbHandoverStart`／`End` 以 `ho_fusion.pair_events` 配對）次數 ÷ (50 UE × 30 s)。
- 併報（不用於選值）：換手間隔中位數；5 s 內換回原 cell 之比例；相鄰窗 serving mmWave cell 改變之比例；無 mmWave serving cell 之 (UE, 窗) 比例。

## 3. 判定
- **參數有生效**：6／10／15 各 run 之換手事件檔與 base 不同，且 R(15) < R(base)。任一與 base 逐位相同 → 該參數未生效，停止回報。
- **目標**：R(x) ≤ R(base) ÷ 5（同一 seed、同一試跑之 base）。
- **選值**：達標者中取 `HoSinrDifference` 最小者。
- 無一達標：回報數字，不自動增加候選值或改 TTT。
- 併報指標若出現明顯副作用（例如無 mmWave serving 之比例大幅上升），如實列出，由使用者決定；不據此自行換值。
- run 未正常結束或名單缺窗 → 該值視為無效。

## 4. 之後（須另經使用者決定）
正式收集（seed 數、機器、磁碟）、分析範圍（規則層與凍結模型之轉移測試，不重訓）。

## 5. 結果（2026-11-30 21:14 UTC 四個 run 皆正常結束；分析 `analyze_lowho_pilot.py`，輸出 `data/results/phase2/d50_lowho_pilot_v1/metrics.json`；t ∈ [1, 31) s）
| run | 換手次數 | R（次/UE/秒） | R ÷ base | 間隔中位數 s | 5 s 內換回 | 相鄰窗 serving 改變 | 無 mmWave serving |
|---|---|---|---|---|---|---|---|
| base（3 dB） | 866 | 0.577 | 1 | 0.67 | 69.9 % | 29.5 % | 0 |
| 6 dB | 845 | 0.563 | 0.976 | 0.68 | 70.1 % | 30.0 % | 0 |
| 10 dB | 836 | 0.557 | 0.965 | 0.59 | 71.2 % | 27.6 % | 0 |
| 15 dB | 928 | 0.619 | 1.072 | 0.51 | 69.4 % | 29.8 % | 0 |
- 目標 R ≤ 0.115。**無一達標；依 §3「參數有生效」之條件（R(15) < R(base)）亦不成立。** 事件檔與 base 不同，故參數有改變行為，但本試跑未見其降低換手密度；原因未查。依 §3 停止，不自動增加候選值或改 TTT。
- 對照：D-50PH seed 4200（300 s）同時段 R＝0.578。base 與其換手事件、名單於 30.9 s（`clientApp.Stop(simTime − 0.1)`）前逐筆相同；之後 D-50PH 多 1 筆（30.93 s）。
- 單一 seed、30 秒；5 s 內換回之比例於區段末端有截尾。

## 6. 原因查核（2026-12-01，唯讀讀原始碼，未跑模擬；`~/ns-3-mmwave-oran-r11/src/lte/model/lte-enb-rrc.cc`）
- `--handoverMode=FixedTtt` 時走 TTT 分支（約第 4228–4345 行）：**只要最佳 SINR cell ≠ 目前 cell 就排定換手**（第 4320 行附近 `maxSinrCellId != m_lastMmWaveCell`），延遲 TTT 後執行；**沒有 SINR 差值之遲滯**。
- `HoSinrDifference`（`m_sinrThresholdDifference`）在此模式只用於「已排定換手、目標改變時是否重排」（第 4268 行），不決定是否換手。故 3→15 dB 不降低換手密度，與 §5 結果一致。
- `HoSinrDifference` 作為遲滯只在 `Threshold` 模式（`ThresholdBasedSecondaryCellHandover`，第 4565 行起：差值 > 門檻才換）。
- `FixedTttValue` 之型別與檢查器為 `uint8_t`（第 3298–3302 行）；TTT 可調範圍 ≤ 255 ms（更大值會被屬性檢查器拒絕）。

- 更正（2026-12-01）：本節原有一條稱 `OutageThreshold` 綁到 `m_firstSibTime`，係誤讀拼接輸出所致，**不成立**（第 3210–3214 行正確綁定 `m_outageThreshold`），已刪除。

## 7. 建議（待使用者決定；未執行）
另立 pilot v2（同 seed 4200、31 s、只看換手統計、目標仍為 R ≤ base ÷ 5、寫定後才跑）：
- A：`--handoverMode=Threshold`，`HoSinrDifference` 3／6／10。此模式下參數才是遲滯。
- B：維持 FixedTtt，`FixedTttValue` 255（上限）。
- 選值規則同 §3；兩組都不達標即停，回報後再議（例如降低 UE 速度），不自動擴大。
- 代價須揭露：A 改了換手機制本身（不只是密度），對照組與 D-50PH 之差異不只換手頻率。
