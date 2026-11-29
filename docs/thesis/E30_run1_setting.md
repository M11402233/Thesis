# E30 第一組正式 PSRO：設定紀錄（2026-11-29；啟動前寫定）

## 1. 授權（使用者 2026-11-29）
選定版本之必要檢查與四組短試訓全部通過後直接啟動第一組正式 PSRO。第一批實際時間上限 **24 小時**；步數、輪數、停止準則沿用凍結值；保存可續跑之檢查點。到上限未完成即標「未完成」，不改預算；回報進度、速度、剩餘估時，後續批次由使用者決定。

## 2. 本組
| 項目 | 值 | 出處 |
|---|---|---|
| 融合 | v2.1、Δ_A = 0（`ZT_HF_FUSION=v21-dA0`） | `defense_spec_v2_draft.md` §14 |
| 偵測端型態 | **TL**（動態門檻＋學習判定；27 動作） | `research_method_v13_draft.md` §6.2「TL（主）× O-full」 |
| 觀測組 | **舊組**（74 維）。TL⁺ 屬另一組，本批不跑 | E30 §2c |
| 攻擊者觀測層級 | O-full | 同上 |
| 訓練 seed | 0（3 個之第 1 個）。亂數：100000·t ＋ 1000·輪 ＋ 10·fold ＋ 角色（偵測 0／攻擊 1） | `psro.py` |
| 資料 | D-50PH 舊 8 seed（4200–4207），8 fold 留一；`percell_uemed`；severity | E30 §0a |
| 選擇用報酬表 | 訓練 seed（`--payoff-split train`）；測試 seed 只作評估 | E30 §0a |
| 攻擊池 | 初始 step ×0.6、step ×0.8、drift ↓，之後學習型；名單腳本 5 個為固定評估組 | E30 §2c |
| 最佳回應 | 每 fold 至多 300,000 步，每 50,000 步以訓練 seed 驗證保留最佳；T／TL 只在乾淨誤拒率 ≤ F 之存檔中選 | E19 R-f、E30 §2 |
| 輪數／停止 | 至多 12 輪；NashConv ≤ 0.05 × 第 1 輪（R-d） | E30 §2b (4) |
| PPO 超參數 | `psro.py` `HP`（寫入 state.json 之 `meta_runs`） | — |
| 套件 | torch 2.5.1+cpu、gymnasium 1.1.1、stable-baselines3／sb3-contrib 2.6.0、numpy 2.2.6、nashpy 0.0.43、Python 3.10.12 | 新機器 `~/venvs/drl` |

## 3. 執行
- 新機器 `~/zt_dev/psro_run1/`（凍結程式副本；`MANIFEST.md5` 含程式、Round 0 對照、錨點紀錄，啟動時核對，不符即停；`COMMIT` 記 repo commit，故 state.json 之 `git_commit` 為空）。
- 腳本 `scripts/r9/run_psro_v21_run1.sh 86400`；輸出 `data/results/d50ph/drl/psro_v21-dA0_e30_TL/O-full/t0/`（相對於該副本），log `run/batch1.log`、`run/status.txt`。
- 16 個工作行程各固定一個實體核心：P-core CPU 1,3,…,15 ＋ E-core 16–23；單執行緒。兩種核心速度不同，每輪時間取決於最慢之工作。
- 開跑時先做 G4（Round 0 = 獨立對照 `ref_round0.json`），不符即停。

## 4. 檢查點與續跑
- 保存單位：`state.json`（每階段原子寫入：策略池、報酬表、σ、歷史）；每個最佳回應完成後之 `models/r*/…zip` 與驗證曲線。
- **進行中之最佳回應工作不保存中間狀態**：中斷後該工作以相同 seed 自頭重跑（最多損失每個工作行程一個工作之時間）。
- 啟動前以 `scripts/r9/test_psro_resume.sh` 驗證中斷續跑與未中斷執行相同；不同即不啟動。

## 5. 完成與未完成
- 完成：`psro.py` 印出「停止：」（達 R-d 或 12 輪），status 記 `COMPLETE`。
- 未完成：達 24 小時（`INCOMPLETE-time-cap`）。此時之 σ、NashConv、報酬表**僅為進度紀錄，不作結果**。
- 失敗：其他非零結束，停止並回報，不調參數。

## 6. 限制
隨 `defense_spec_v2_draft.md` §14 之限制；單一訓練 seed、單一組，不支持「3 組中幾組成立」之結論（E30 §3）；不訓練、也未驗證偵測端對名單攻擊之適應。

## 7. 啟動前觀察：訓練結果與融合版本之關係（2026-11-29，短試訓；數值不引用）
四組短試訓於 v2（`hf2`）與 v21-dA0（加速版）之 `payoff`、`payoff_test`（各 15 格之整數計數）、`history`、`sigma` 逐項相同；只有名單評估組不同（各 15 格中 6 格）。訓練池只含 delay 攻擊，名單乾淨時兩版之判定相同，故**主訓練不隨 v2／v2.1 改變，版本差異只出現在名單評估組**。正式組是否同樣成立，可用保存之模型重做名單評估組核對（不需重訓）。
