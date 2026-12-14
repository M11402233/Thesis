# E39 L2-list：外部方法於名單攻擊之同條件比較（規格 v0，2026-12-12；使用者 12-12「寫程式並開始跑」即採用，未改內容）

> 事後新增：E39 L2 結果（`E39_E41_results.md`、`judge_xacell.txt`）產出後提出。動機：X-A 以 cell 層級排除時，下修延遲攻擊之效率高於 SR／UR；但 L2 未含名單攻擊，「C-ZT 之身分層涵蓋外部方法看不到之攻擊」目前無同條件數據。正文須標為事後新增。

## 0. 參照（設計依據，逐項列出）
| 項目 | 位置 | 內容 |
|---|---|---|
| 捏造 | `xapps/verification/residuals/run_D50PH_attacks.py:25` `add_fake` | 只在名單（`mm_rows`）加入假 IMSI（FAKE0＋m），**不加延遲樣本（si）、不加 du 紀錄** |
| 刪除 | `run_D50PH_v21_compare.py:63` `apply`（strategy = causal_own）＋ `run_D50PH_attacks.py:63` `drop_samples` | 自名單刪除，並刪除該 UE 之延遲樣本 |
| 名單腳本 | `xapps/verification/adversarial/game_core_hf.py:224` `ListScript` | 自 t0 起每窗持續；`sd.view(atk, script)` 產生攻擊後之 view |
| X-A 輸入 | `scripts/e39/e39_common.py:111` `ue_records` | 只處理有效延遲之 UE（v > 0）；thp／prb 取自 du |
| X-L 輸入 | `e39_models.xl_flags` | cell 層級延遲（log 與 peer 中位數差） |
| X-R 輸入 | `e39_common.py:100–108` `cell_feat` | 10 維含名單計數 Number／New／Left UEs、Σthp、Σprb、thp mean／std、SINR mean／std |
| E41 環境 | `scripts/e39/e41_order.py` | 定位一律 last-record（`simple_locate.ci_scope_last`）；S1 ＝ 只用硬性證據；S2 ＝ SR ＋ last-record |

## 1. 問題
1. 外部方法單獨使用時，名單攻擊（刪 1／2／4、捏造 1、刪 1 ＋ ×0.6）之竄改報告准入率為何？
2. 外部方法放入 C-ZT 後，是否同時保有 C-ZT 身分層之名單防護與外部方法之延遲防護（組合不損失任一方）？

## 2. 攻擊對 view 之作用（依 §0，不另行設計）
- 刪除：被刪 UE 自名單、延遲樣本與 **du 紀錄**一併移除（攻擊者於 KPM 組裝點刪除該 UE 之全部逐 UE 量測；du 之移除為本實驗須新增之處理，與威脅範圍一致）。
- 捏造：假 UE 只出現在名單；無延遲、無 du。**不另設「捏造者亦附假延遲／假 KPI」之變體**（現行 ListScript 無此行為；列為限制）。
- 攻擊 cell 逐一輪替（同 E41：`sd.cells_all`），窗 ≥ t0。

## 3. 政策（同一 held-out seed 4208–4215、同一 L1 模型、同一 E41 環境）
| 政策 | 定義 |
|---|---|
| none | 全部准入 |
| S1 | E41 S1_id_last（只用硬性證據） |
| S2 | E41 S2_peer（SR ＋ last-record） |
| X-L／X-R\|alone | 被標記之 cell 不准入 |
| X-A\|alone | 丟棄被標記之 UE 紀錄並重算（主列，同 L2） |
| X-A\|alone-cell | X-A cell 旗標 → cell 不准入（同 §1.7） |
| X-*\|in-CZT | S2 ＋ 外部旗標（旗標且下限為 trusted → low-trust；同 L2 之 InCZT，但定位改 last-record） |

外部偵測器對攻擊後 view 之輸入：X-L 以 view 之 cell 延遲；X-A 以 view 之逐 UE 紀錄（被刪者消失）；X-R 以 view 之名單計數、du 與延遲重算該 cell 之 embedding，並進入其他 cell 之 X2（同 L2 之 `xr_scores`）。

## 4. 指標
- 主要：被竄改報告之准入率（tampered_admitted）。
- 次要：攻擊者被准入率、誘導率（只對 del1＋×0.6 有意義）、其他節點排除率（節點層；X-A 另報紀錄層）、late_share。
- 乾淨情境照報（作為代價）。

## 5. 檢查（任一失敗即停，不調參）
- **K-L1**：乾淨情境下，各 X\|alone 之旗標與 L2 乾淨旗標逐窗相同。
- **K-L2**：in-CZT 於外部旗標為空時，與 E41 S2 逐窗相同（每種攻擊）。
- **K-L3**：none、S1、S2 之計數與 `E41/E41.json` 逐筆相同。
- **K-L4**：X-R 名單覆寫介面於「覆寫 ＝ 原名單」時，分數與 L1 逐位相同。
- **K-L5**：刪除攻擊下，攻擊 cell 以外各 cell 之 X-A 紀錄與乾淨相同。

## 6. 判讀（執行前寫定）
- **(a) 外部方法之名單盲點**：S1 之竄改准入率低於 X\|alone 者 ≥ 6/8 seed（每種名單攻擊、每個外部方法分別陳述）。
- **(b) 組合不損失**：X\|in-CZT 同時滿足 ① 名單攻擊之竄改准入率 ≤ S1 ＋ 0.01、② L2 下修延遲攻擊之誘導率 ≤ X\|alone-cell（X-A）或 X\|alone（X-L、X-R）＋ 0.01，≥ 6/8 seed。① 部分由結構保證（in-CZT 含 S1 之硬性證據），正文須明說；② 取 L2 已有數據，但 L2 用凍結 EAL、本實驗用 last-record，故 ② 須於本實驗之環境重算下修延遲攻擊（×0.8、×0.6、漂移 1 %）。
- **(c) 代價**：並列各政策之乾淨排除率；不與保護合併為單一分數。
- 外部方法若於某名單攻擊之竄改准入率低於 S1（≥ 6/8），照實寫為外部方法之優勢。

## 7. 執行
- 舊機器（4 核），3 worker；預估每 seed 15–25 分鐘（X-R 每個攻擊 cell 須重算 embedding）。
- 程式：`scripts/e39/e39_L2_list.py`（新），輸出 `data/results/phase2/e39_external/L2_list/`，拒絕覆寫；先以 1 seed 冒煙測試寫入 scratchpad。
- 需新增：`e39_models.Models` 之名單／du 覆寫介面（K-L4 檢查）。

## 8. 限制（正文須寫）
- 捏造只有名單、無假延遲／假 KPI；附假 KPI 之捏造者可被 X-A 看到，未評估。
- 外部模型只訓練一次（4200–4205），未針對名單攻擊訓練；X-R 原設計為 Rogue Cell 偵測，名單計數為其特徵，但門檻以乾淨 1 % 定（held-out 8.4 %，不可比，見 L1）。
- 學習型攻擊者未含（同 E39 L3，新機器）。

## 9. 執行紀錄與偏離（2026-12-13 核對）
- 執行：8/8 seed，K-L0、K-L1、K-L2、K-L3、K-L5、E39-K2 通過；判讀 `scripts/e39/e39_judge_L2_list.py` → `judge_L2_list.txt`。
- **偏離 1（K-L4 未實作）**：未新增 `Models` 覆寫介面，改為暫時替換 `M.S[seed]`／`M.REC[seed]`；K-L4 以 K-L1「恆等重建後三方法旗標 = 乾淨旗標」代替，但只在每 seed 之第一個 cell、比旗標不比分數。
- **偏離 2（K-L1 定義）**：§5 原寫「與 L2 乾淨旗標逐窗相同」；程式比的是同一模型於本程式內算出之乾淨旗標。事後補核（12-13）：不依賴定位之政策（none、X-L|alone、X-R|alone、X-A|alone、X-A|alone-cell）於 clean、×0.8、×0.6、漂移 1 % 之計數（win、node_n、node_ex、atk_n、atk_adm、opp、lured、avail）與 L2／L2_xacell 逐筆相同，1,280 項 0 不符。名單攻擊路徑（攻擊後重建）只有 K-L1 之第一個 cell 覆蓋。
- **偏離 3（X-A 丟紀錄重算未內建 E39-K4）**：本程式未重做「未丟紀錄時重算值 = 上報值」之檢查；由上項延遲情境計數逐筆相同間接覆蓋。
- `late_share` 於判讀腳本中以 tam_n 為分母，平均可 > 1（分子含非竄改窗），不得引用。
