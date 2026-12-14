# 規格 E30 v2：持續攻防演化之重做（2026-12-09 草案；寫於任何 v2 執行之前）

> 使用者 2026-12-09：「重做 E30 並修正可能出現的問題」；範圍 = 原規格全部 18 組（TL／T／F × O-full／O-outcome × 訓練 seed 0–2）；最終測試用**新收集之 seed 4216–4223**；為騰出磁碟，4208–4215 之 `_work_*` 先逐檔核對再刪。
> 本規格**只改下列 V2-1～V2-6**，其餘（報酬、hold、發布時點、攻擊池、名單評估組、J1–J7 判準、§6 數值、C-1～C-9）一律沿用 `E30_coevolution_spec.md` v1.5。
> **事後性質須揭露**：本版寫於已看過 v1.4 第一組、v1.5 兩組、候選重建（`E30_run1_analysis.md`、`E30_cap_candidates_analysis.md`）、E31–E33、E33 追加分析（A2）之結果之後；修正項目即依這些結果而定。

## 0. 要修正之問題（皆有出處）

| # | 問題 | 證據 |
|---|---|---|
| P1 | 報酬與上限互相矛盾：訓練目標不含可用性，上限只在選存檔時作用 | 候選重建：288 個候選中「乾淨多擋 ≤ 0 且多抓 > 0」0 個；「全部判 low-trust」之報酬 −0.025 高於 D0 −0.059（`E30_cap_candidates_analysis.md` §5） |
| P2 | 退回規則版造成假收斂：無合格存檔 → 該 fold 用 D0，NashConv ≈ 0，第 2 輪即停止 | v1.5 t0、t1：有合格存檔之 (輪, fold) 4／32；兩組皆於第 2 輪以 NashConv 0.0000 停止（同上 §2） |
| P3 | 選模與上限在訓練用資料上判定，換資料即超過 | E33 追加 A2：新 seed 上 L 有 85／192 個模型超過上限，其中 80 個在乾淨重放即超過 |
| P4 | 學習版之超限多為 rejected（不只非 trusted） | 同上：63 個只超 rejected、20 個兩者皆超 |
| P5 | 正式佇列全部用舊觀測組（`--obs base`），T⁺／TL⁺ 從未進 PSRO | `scripts/r9/psro_v15_chain.sh` |
| P6 | 最終留出已被讀過：4208–4215 已用於 E32／E33／E35／E36 | `D50PH_heldout_collection_spec.md` §5–6 |

## 1. 修正內容

**V2-1 可用性進入訓練目標（P1、P4）**。偵測端最佳回應（F、T、TL 皆同）之訓練環境，於每個乾淨決定加兩個限制項（同 E31／E33 之拉格朗日法，擴為兩項）：
- c_nt = [本決定非 trusted] − [規則版凍結門檻同一 (節點, 秒) 非 trusted]
- c_rej = [本決定 rejected] − [規則版同一 (節點, 秒) rejected]
- 訓練 reward r′ = r − λ_nt·c_nt − λ_rej·c_rej；每個 rollout 結束 λ ← max(0, λ + η·mean(c))，η = 0.05（同 E31 C-TLp、E33），λ 初值 0。
- λ 只用於訓練；報酬表、NashConv、J1–J7 之 u_det 仍為原 reward（§2a），不含 λ 項。
- 實作：`psro.py --v2`（`lag_env_class`、`lag_callback`）；每個存檔之 λ 軌跡寫入 `*_curve.json` 之 `lambda_log`。

**V2-2 選模改用另一個 seed（P3）**。每個 fold f：測試 seed = 第 f 個、驗證 seed = 第 (f+1) mod 8 個、訓練 = 其餘 6 個（同 E31 之切分）。
- 偵測端與攻擊者之最佳回應皆只在 6 個訓練 seed 上訓練；每 50k 步之存檔評分與兩個上限（乾淨 rejected ≤ D0、乾淨不准入 ≤ D0，容許差 0）**只在驗證 seed 上**計算。
- 報酬表（meta-solver、NashConv、下一輪對手）仍取該 fold 全部 7 個非測試 seed（同 v1.1 §0a）；`payoff_test` 只供評估。
- 仍無合格存檔 → 該 fold 用 D0（`.floor.json`），照實記錄。

**V2-3 退回規則版不得觸發停止（P2）**。每輪記 `det_adopted`（8 個 fold 中採用學習存檔者）與 `det_fallback_folds`。
- 退回 D0 之 fold > 2（即 > 1／4）之輪為「不算數輪」：不套停止規則、不作為 NashConv 基準。
- NashConv 基準改為「第一個算數輪」之值（記 `nashconv_ref_round`）；停止規則 NashConv ≤ 0.05 × 基準，僅於基準輪之後之算數輪適用。上限 12 輪不變。
- 結果必報：各輪採用率；整組採用率 < 50 % 者，J2／J3／J5／J7 只能寫「學習版多數時候未被採用」，不得寫偵測端適應。

**V2-4 觀測組（P5）**。T、TL 一律用新觀測組（T⁺／TL⁺，178 維，§2c (1)）；F 只有舊組（程式限制，`--obs plus` 只用於 T／TL）。故 18 組 = TL⁺、T⁺、F × O-full、O-outcome × 訓練 seed 0–2。

**V2-5 最終確認用新 seed 4216–4223（P6）**。
- 收集：同 `D50PH_heldout_collection_spec.md` 之管線（r11 凍結建置、相同命令列與環境、r12a 前綴），只改 seed 範圍與輸出目錄（`data/ues50_ph_r11_final_seeds/`、`data/d50ph_r12a_prefix_final/`、`data/results/phase2/D50PH_final_phase0/`）；驗收與 K4 已知偏離之處理同該規格 §3、§6-1。
- **本規格與程式凍結（寫入 MANIFEST.md5）後才讀這 8 個 seed**；讀取前不得改 V2-1～V2-6、J1–J7 與下列判準。
- 評估：每組最後之 σ_D 與規則版 D0，在新 seed × 8 個 fold 模型（不在新 seed 上訓練，估計量取該 fold 之 6 個訓練 seed，同 `e32_newseed.py`）上，對 (a) 3 個初始腳本攻擊、(b) 該組最後之 σ_A、(c) E29 未知攻擊集、(d) 名單評估組，計算 TPR_nontrusted、TPR_rejected、乾淨不准入、乾淨 rejected、C_strict 誘導率、steering regret、hold 之可用性代價（§2b (3)）。seed 為單位。
- **事先寫定之判準**（每組）：「學習版在新 seed 上優於規則版」⟺ 8 個新 seed 中 ≥ 6 個同時滿足 (i) 乾淨不准入 ≤ D0、(ii) 乾淨 rejected ≤ D0、(iii) 對 (b) 之 TPR_nontrusted 高於 D0。另報逐 seed 差與 t 區間（df 7）。3 個訓練 seed 中 3 組成立才寫「成立」，2 組寫「多數情形成立」（同 §3）。

**V2-6 不改者**。λ 之外之報酬（§0、§2a）、步數（300k／每 50k 存檔）、PPO 超參數、攻擊者範圍 [0.5, 1.5]（E38 另行檢查範圍是否綁住）、輪數上限 12、hold 與發布時點（§2b）、攻擊池與名單評估組（§2c）、J1–J7、§6 數值。

## 2. 檢查（任一失敗即停，不調參數）
- V-1：`--v2` 不加時，`psro.py` 之行為與修改前逐位相同（以既有 v1.5 冒煙設定重跑，`*_curve.json` 與 `state.json` 之報酬表相同）。
- V-2：限制項單元測試：恆選規則版判定之偵測端，c_nt、c_rej 之和恆為 0、λ 恆為 0。
- V-3：切分：每個 fold 之訓練 6 個、驗證 1 個、測試 1 個互斥且聯集為 8 個 seed；`*_curve.json` 記錄之 `select_seeds` 只有驗證 seed。
- V-4：原 C-1、C-6～C-9、G4、`check_ntcap.py` 重跑通過。
- V-5：冒煙（fold 0、2 輪、步數 20k）：每個存檔都有 `lambda_log`、`det_adopted` 寫入 history。冒煙結果不得引用。

## 3. 運算與排程（估計）
- 每組：第 1 輪 v1.4 實測約 2,500 s／輪（16 workers）；12 輪上限 → 每組至多約 10–30 h；18 組依序約 9–20 天（未含 T⁺／TL⁺ 較大觀測之額外成本）。每組上限 36 h（v1.5 為 24 h，因 v2 不再提早停止）；超過記 INCOMPLETE 照報。
- 新 seed 收集約 3 天（8 個同時），與 PSRO 同時進行時 CPU 分配：收集 8 核、PSRO 16 workers；E38 完成前 PSRO 不啟動。
- 舊佇列 `~/zt_dev/psro_v15/PAUSE` 保留不動；v2 另開 `~/zt_dev/e30v2/`，輸出 `data/results/d50ph/drl/psro_v21-dA0_e30_<mode>[_plus]_v15_v2/`，不覆寫任何既有輸出。

## 4. 先寫定之解讀
- 若多數組採用率 < 50 %：E30 結論為「在可用性不高於規則版之條件下，學習型偵測端多數時候找不到比規則版更好之策略」，與 E31／E33 之方向一致，不得寫成賽局收斂。
- 若採用率高但新 seed 判準不成立：寫「訓練／驗證資料上之改善未延伸至新資料」。
- J1（攻擊者找到新有效攻擊）不得解讀為防禦成功（§3 原文）。
- NashConv 下降只表示池內最佳回應之增益變小，不表示服務可用性良好（§2b (4)）。
