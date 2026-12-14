# S1–S5 窮舉檢查規格（2026-12-09；寫定於執行之前）

目的：5.9 之五項安全性質（事先登錄）是否在遊戲環境之實作上成立。檢查失敗即**照報並改寫宣稱**，不改程式讓它通過（硬性規則 5）。

## 範圍
- 資料：D-50PH 全部 8 個 seed（4200–4207，無保留）；每個 seed 之全部 cell；情境六種：乾淨、漂移 1 %/秒（t0 = N/2）、×0.6 階躍（同 E32 之設定），及三種名單竄改（刪 1 人 causal_own、刪 2 人 fixed、捏造 2 個假 IMSI；會產生 `located`／等待）。第一輪（乾淨、漂移、×0.6）執行後發現 L1 與「證據不可得」於這三種情境一筆都沒出現（S1、S2 空成立），故增列名單竄改情境與下列規則層窮舉（v1.1，寫於增補執行之前）。D-S12：**本輪不做**（需另建 12 UE 之資料載入；列為未完成）。
- 環境：`ZT_DATASET=d50ph ZT_DELAY_SOURCE=percell_uemed ZT_FUSION_ORDER=severity ZT_HF_FUSION=v21-dA0`，`game_core_hf`（凍結之融合 v2.1）。偵測端模式 TL（動作 27 種）。
- 對象：該情境每個 (節點, 窗) 於 45 個門檻格點（τ_S 9 格 × τ_H^reject 5 格）之下限 `floor_at`，及 27 種動作之最終判定。

## 規則層窮舉（v1.1 增列）
對 `zt_kpm_xapp.fuse_detail` 之完整離散輸入空間窮舉：C_i ∈ {conserved, violated} × 持續窗 ∈ {0, 1, 2, 3} × S_i ∈ {normal, violated, unavailable} × H_i-D2 ∈ {normal, violated} × D3 ∈ {無, normal, violated} × D1 ∈ {normal, weak, strong} × D1 證據綁定 ∈ {是, 否}（864 組）。S1：任一硬否決成立（C_i 違反且持續 ≥ L_C、D2 違反、D3 違反）→ 判定須為 rejected。S2：S_i 不可得 → 判定須 ≠ trusted。另記「C_i 違反但持續 < L_C」（`R1_CI_PENDING`）之判定分布——該規則表登錄為 low-trust 而非 rejected，故**不屬 S1 之「否決」**；若 5.9 之 S1 文字把它算入 L1 否決，須改寫。

## 嚴重度
trusted ≺ abstain ≺ low-trust ≺ rejected。`hold` 與 `absent` 不是信任狀態，不入嚴重度比較；另檢查 `hold` 之成立與否與門檻無關。

## 性質之可檢查定義
- **S1**：下限之規則代碼屬 L1（`R1_*`、`located`）者，在 45 個格點全部為 rejected，且該 (節點, 窗) 之 L1 集合與格點無關；27 種動作之最終判定皆為 rejected（`mask_th` 不允許更寬之標籤；更嚴者無）。
- **S2**：S_i 不可得（`inf["si"] == "unavailable"`）者，下限在任何格點皆不為 trusted，且標籤 ∈ {abstain, low-trust, rejected}；27 種動作之最終判定皆不為 trusted。（xApp 層之 `EVIDENCE_GATE` 在 `zt_kpm_xapp.enforce`，不在遊戲環境；本檢查只涵蓋遊戲環境之下限與動作，不涵蓋 `enforce`。）
- **S3**：(a) 單調：對任一 (節點, 窗)，格點 g₁ ≤ g₂（兩維皆不大於）時 sev(g₁) ≥ sev(g₂)；(b) 在區間最寬端 (τ_S = 6、τ_H = 4)，sev ≤ 其他所有格點之 sev；(c) 27 種動作中被 `mask_th` 允許者，最終判定之 sev ≥ 最寬端下限之 sev。任一不成立 → S3 不成立，列出反例筆數與最小反例。
- **S4**：45 個狀態 × 9 種移動：允許之移動與起點各維差 ≤ 1 格；`mask_th` 禁止走出格點。另於實際執行時，最終門檻序列之逐秒變化 ≤ 1 格（以 `decide_node_th` 連續呼叫驗證）。
- **S5**：每筆判定記錄「所用門檻」與「規則代碼」。檢查 `ep.final[(k,j)]` 之欄位是否含門檻；僅有規則代碼者 → 報為「規則代碼有、門檻未隨筆記錄」。不修改記錄格式。

## 輸出
`data/results/phase2/s1s5_check/summary.json`（各性質之測試筆數、反例筆數、前 20 個反例）與 `s1s5.log`。腳本 `xapps/verification/adversarial/s1s5_check.py`；於新機器執行；已存在輸出目錄即停。
