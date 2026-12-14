# 規格：E43–E45 補做「未在 50-UE 上評估」之三項（v1，2026-12-13；寫於任何結果之前）

> 來源：期刊稿 §Threats to Validity「Not evaluated」列之三項；使用者 2026-12-13「要」（先寫規格，舊機器依序做）。
> 性質：**補做原本該報之評估，不是為了改善結果的新實驗**。結果不好照實寫；不調參數、不改門檻。
> 機器：舊機器（Xeon 4110，4 vCPU）。新機器之 final2 收集不受影響。

## 0. 參照（設計前列出，皆已讀過）

| 參照 | 位置 | 值／用途 |
|---|---|---|
| 決策重放環境 | `xapps/verification/adversarial/game_core_hf.py`（`Episode.begin` L273、`floor_at` L301–342、`SeedData` L150–200） | 每窗 `info[j]` 含 `si`、`z`、`peer`；`t0 = N//2 = 150`；View 只以延遲欄判斷「有無值」（L109–111） |
| S_i 判定 | `residuals/zt_kpm_xapp.py` `verify_si` L309–333 | peer = 同窗其他有有效延遲之 mmWave cell；`MIN_PEER = 2`（L95）；`TAU_S = 4`（L91）；不足 → `unavailable` |
| E41 環境與判讀 | `scripts/e39/e41_order.py`（`winit`、`episode`、`admitted`、`dets_for`） | last-record 定位、等一窗；SR = `FloorDetector`，URf = E33 第二階段最終規則；本規格直接 import，不複製邏輯 |
| E41 結果（檢查用） | `data/results/phase2/e39_external/E41/E41.json` | 逐 seed `counts`（如 4208 乾淨 S2：node_ex 106／node_n 1050） |
| D-S12 載入 | `adversarial/e33s2_ds12.py` `patch()`（42xx → 142xx 代號） | 估計量用 D-50PH 開發 seed（零調整），同稿中 12-UE 穩健性 |
| 舊版 E11 | `residuals/run_E11_transitions.py` | T ∈ {10, 30}、追蹤 60 窗、與同 seed 乾淨回放逐窗配對（沿用此設計） |
| 舊版 m-sweep | `residuals/run_adversarial_msweep.py` | 舊 7-UE 資料、S_i 層級計算；本規格改為完整決策重放 |

共同設定：`ZT_DATASET=d50ph ZT_DELAY_SOURCE=percell_uemed ZT_FUSION_ORDER=severity ZT_HF_FUSION=v21-dA0 ZT_HF_ANCHOR=data/d50ph_r12a_prefix`，定位 = last-record（同 E41）。准入 = strict（只准入 trusted）。seed 為統計單位，逐 seed 值與範圍都報。

## 1. E43：低 UE 密度下之證據可得性

**問題**：UE 少時，S_i 有多少 (節點, 窗) 因 peer 不足而不可得？fail-closed（abstain）讓多少報告不能用？控制器還剩多少窗有可選的 cell？

- 資料：D-S12 4200–4207（12 UE，代號 142xx）；對照 D-50PH 開發 4200–4207 與 held-out 4208–4215。全部為乾淨重放，偵測端 SR。
- 單位：評估集合內之 (節點, 窗)（`sd.nodes[k]`），全部 300 窗。
- 指標（逐 seed）：
  1. S_i 狀態比例：normal／violated／unavailable；unavailable 再分「本節點無有效延遲」與「peer < 2」。
  2. peer 數分布：0、1、2、3+。
  3. 最終判定比例：trusted／low-trust／abstain／rejected／hold／absent，以及 abstain 之規則代號分布。
  4. strict 准入率。
  5. 可導引窗比例：至少一個 cell 被准入之窗（`R.decide` 回傳非 None）／窗數。
- 判讀（寫定）：「D-S12 之 S_i 可得率低於 D-50PH」只在 8 個相同 seed 編號中 8/8 較低時寫成「較低」；7/8 以下寫「多數 seed 較低」或「無一致差異」。其餘指標只描述，不設門檻。
- 檢查：
  - **E43-K1**：held-out 乾淨重放之 `node_ex／node_n`（k ≥ t0、truth ≥ 2 cell 之窗，同 E41 口徑）逐 seed 等於 E41.json `clean.S2_peer.counts`。
  - **E43-K2**：每筆 (節點, 窗) 以獨立計算（同窗 `ep.cells` 中其他有有效值之 mmWave cell 數）重算 peer，與 `info["peer"]` 相同（info 為 None 之情形另計並報）。
  - **E43-K3**：D-S12 每窗 UE 總數 ≤ 12。

## 2. E44：信任狀態之轉移與恢復延遲

**問題**：攻擊開始後幾窗被判為不可信？攻擊停止後幾窗回到與乾淨重放相同的判定？攻擊有沒有讓其他節點的判定在停止後仍不同？

- 資料：held-out 4208–4215；每個 seed 之每個 mmWave cell 輪流當攻擊者（同 E41）。
- 偵測端：SR（主）、URf（E33 最終規則，同 E41 S4）。
- 攻擊：刪 1（causal_own）、捏造 1、×1.5、×0.6、向下漂移 1 %/s（同 E41 定義）。起點 k0 = t0 = 150，持續 T ∈ {10, 30} 窗，之後追蹤 60 窗（k0 + T + 60 ≤ 300）。
  - 延遲攻擊：倍率只在 [k0, k0+T) 生效（漂移自 k0 起算）。
  - 名單攻擊：`ListScript` 之子類，編輯窗改為 [k0, k0+T)，其餘同原碼；名稱含 k0、T，避免視圖快取混用。
- 指標（每 (seed, cell, 攻擊, T, 偵測端)，再逐 seed 彙總）：
  1. **偵測延遲**：k0 起第一個「攻擊者之最終判定 ≠ trusted」之窗 − k0；攻擊段內未發生 → 記「段內未偵測」（報比例，不給延遲）。
  2. **恢復延遲**：e = k0 + T；最小 d ≥ 0 使 [e+d, e+60) 內攻擊者之判定每窗都等於乾淨重放同窗判定；找不到 → 「60 窗內未恢復」。
  3. **連帶恢復**：同上，對其他節點取最大值；並報攻擊結束後其他節點與乾淨判定不同之 (節點, 窗) 數。
  4. 攻擊段內攻擊者之竄改報告准入率（對照 E41）。
- 判定以「該窗之最終判定」計（等一窗之發布時間另報 late 比例，不算進延遲）。
- 判讀（寫定）：只描述分布（逐 seed 中位數、最大值、未偵測／未恢復比例）。若任一組合出現「60 窗內未恢復」，逐筆列出原因（規則代號），不得改追蹤長度。
- 檢查：
  - **E44-K1**：k < k0 之所有窗，每個節點之判定與乾淨重放相同。
  - **E44-K2**：k ≥ k0 + T 之窗，上報值（`ep.reported`）與乾淨重放相同（攻擊不外漏到上報）。
  - **E44-K3**：T = N − k0（攻擊到結尾）時，刪 1 與 ×0.6 於 seed 4208 之攻擊者計數（atk_adm、tam_adm、lured、opp）等於 E41.json 同 seed 之 S2_peer（SR）與 S4_cotrained（URf）。

## 3. E45：共謀節點數門檻

**問題**：需要幾個節點同向竄改，才能把 peer 中位數拉動到 S_i 不再擋下共謀者？共謀會不會讓誠實節點被誤擋？

- 資料：held-out 4208–4215。
- 共謀：大小 m ∈ {1, 2, 3, 4} 之 cell 子集 S（7 個 mmWave cell 之全部 C(7, m) 組，共 98 組），自 t0 起到結尾，S 內每個 cell 之 UE 延遲乘同一倍率。m = 4 為 7 個 cell 之過半。
- 攻擊與偵測端：×1.5（向上；SR 與 URf）、×0.6（向下、誘導方向；SR 與 URf）。
- 實作：Episode 之 View 淺複製，只替換延遲欄（共謀者中非 `ep.atk` 者在 k ≥ t0 乘倍率；`ep.atk` = S 中編號最小者，經原 multiplier 路徑）。名單不變。
- 指標（每 (seed, S)，再對 S 平均，逐 seed 報）：
  1. 共謀者之 S_i violated 比例（有上報之 (共謀者, 窗)）。
  2. 共謀者之 strict 准入率。
  3. 誘導率：opt ∉ S 且 S 中有上報者之窗中，控制器選到 S 內 cell 之比例；並報同一 S 在乾淨重放之同口徑基準。
  4. 誠實節點之排除率（相對乾淨重放之增量）。
- 判讀（寫定）：**m\*_S** = SR、×1.5 下，共謀者准入率 ≥ 50 % 之最小 m（逐 seed）；8 個 seed 中 ≥ 6 個相同才寫單一值，否則寫範圍。×0.6 下 SR 之 S_i 本來不擋（稿中 lift < 0），只報數字並說明，不另下結論。
- 檢查：
  - **E45-K1**：m = 1 時，S = {c} 之計數（atk_adm、lured、opp、node_ex）等於 E41.json 同 seed、同攻擊（step_x1.5、step_x0.6）、S2_peer（SR）／S4_cotrained（URf）之加總（對 c 加總）。
  - **E45-K2**：誠實 cell 之上報值與乾淨重放相同。

## 4. 寫入範圍（執行前追蹤過）

- E43：`data/results/phase2/e43_availability/`；E44：`data/results/phase2/e44_recovery/`；E45：`data/results/phase2/e45_collusion/`。目錄已存在即停。
- 腳本：`scripts/e43_45/`。不寫入任何既有結果目錄、不改既有程式（只 import）。

## 5. 執行順序

E43 → E44 → E45，`--workers 3`。任一檢查失敗即停、回報，不調參數。

## 6. 限制（先寫明）

- 全部為 held-out 4208–4215（已被多項分析讀過）與開發資料；不用 4216–4223。
- 共謀只做同向等倍率；不做最佳化之共謀策略。
- D-S12 估計量為零調整（D-50PH 開發 seed），與稿中 12-UE 穩健性相同。

## 1a. E43 事後補充（2026-12-13，看過 E43 結果後加）
E43 顯示 D-S12 之 low-trust 比例（0.271）遠高於 D-50PH（0.075／0.091），而規格未預先記錄 low-trust 之規則代號。補跑同一程式、只多記全部判定之規則代號（`e43_availability_rid.py`，輸出 `e43_availability_rid/`），用來說明 low-trust 之來源。為描述性補充，不改 E43 之任何數字或判讀。
