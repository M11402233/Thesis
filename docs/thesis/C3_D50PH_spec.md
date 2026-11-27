# C3 於 D-50PH：同資料、同攻擊、同誤報之偵測方法比較（v1，2026-11-27，執行前寫定）

- 依據：`C3_same_condition_comparison_spec_v0.md` §2–§7（v2 最終作法：LSTM 獨立校準 seed＋logit 門檻；主指標 lift）。本檔只記錄移植至 D-50PH 之差異；其餘照 v2。
- 使用者 2026-11-27 指示：**不更改原始 S_i 設定**；先確認訓練、門檻校準與測試資料分離；**測試誤報率不同時不得直接以偵測率判定優劣**。
- 撰寫前已看過：D-50PH 之 S_i 乾淨結果與 `d50ph_attacks_v1`（S_i 對小幅階躍與調低無效）。**未看過**任何 M1–M8 於 D-50PH 之輸出。

## 1. 資料與樣本
- cell 值 = 該 cell 當窗各 UE 有效延遲區間平均之中位數（`ZT_DELAY_SOURCE=percell_uemed`，`percell_source.si_windows(eff=True)`），同 `ho_fusion`；含換手窗，不濾除。
- 樣本：(seed, mmWave cell)；序列 = 受測 cell 有值且同窗有值之 peer ≥ 2 之窗（同 v2：MIN_NEIGHBOR 2、MIN_LEN 40）；t0 = n // 2。
- 8 seed（4200–4207），LOSO 8 fold。C3-0 改為：8 seed、樣本數 = 實際（D-50PH 預期 56），列出。

## 2. 資料分離（逐 fold 程式檢查，失敗即停）
| 用途 | seed |
|---|---|
| 測試 | 受測 seed ts |
| M1–M6 之尺度與 1% 門檻、CUSUM 之 h | ts 以外 7 seed |
| M7／M8 之訓練（含特徵正規化之 median 與尺度） | ts 與校準 seed 以外 6 seed |
| M7／M8 之 1% logit 門檻 | 校準 seed cs = ts 之下一個 seed（循環） |
- **與 v2 之差異（揭露）**：v2 之 LSTM 特徵正規化統計量（median、尺度）取自 7 seed（含校準 seed）；本版改為只用 6 個訓練 seed，使校準 seed 完全不進入訓練。M1–M6 不受影響。
- 檢查 C3-S：ts ∉ 訓練集合；cs ∉ LSTM 訓練集合；cs ≠ ts；測試序列之任何值不進入任何門檻或尺度（以集合交集斷言）。

## 3. 方法
- M1–M8 照 v2。M3 之尺度改為原始 S_i 之尺度（訓練 seed 之 mmWave (cell, UE, 窗) 值之 1.4826·MAD，同 `ho_fusion`），門檻照 v2 取 1%；因 M3 為線性，尺度不影響 1% 門檻下之告警。
- **新增 M0 = 原始 S_i**：同 `ho_fusion`／`zt_kpm_xapp.verify_si`（同窗 peer 中位數、原始尺度、τ_S = 4；不校準到 1%）。此列即本研究之偵測器本身，不改任何設定。
- 檢查 C3-K：M0 於乾淨測試序列之告警，須與 `d50ph_fusion_v1` 註記中同 (seed, cell, 窗) 之 `S_i == violated` 逐窗相同。

## 4. 攻擊與指標
- 攻擊照 v2：×1.2、1.3、1.5、0.9、0.8、0.6；漂移↓ 1 %/秒（下限 ×0.5）、漂移↑ 1 %/秒（上限 ×2）；作用於 cell 值（等價於該 cell 全部 UE 值同乘）。
- 指標照 v2：測試乾淨逐窗誤報（clean_fpr）、clean_any、lift、未偵測比例、首次偵測延遲；M6 另報 ARL0。

## 5. 比較規則（使用者指示，執行前寫定）
- 主比較只在**測試乾淨誤報相近**之方法間進行：各方法 seed 平均之 clean_fpr 落於 [0.5 %, 2 %]（目標 1 % 之 0.5–2 倍）者標為「可比」。
- 不可比之方法（含 M0 原始 S_i、M1 範圍檢查、M6 CUSUM，以及 clean_fpr 落在區間外之任何方法）只報其自身數字與 clean_fpr，**不以偵測率或 lift 判定優劣**。
- 可比方法之間亦只陳述「在此誤報水準下 lift 較高／較低」，不外推至其他資料或誤報水準。
- 不另做以測試資料調門檻之「誤報對齊」（會破壞資料分離）。

## 6. 其他檢查
- C3-2：M7、M8 每 fold 訓練 balanced accuracy ≥ 0.80；未過之 fold 不採計並記錄。
- C3-3：固定種子、`torch.use_deterministic_algorithms(True)`；同機重跑逐位相同（K-d）。
- 失敗即停，不調參數。

## 7. 執行與輸出
- 腳本 `scripts/advisor_20261118/run_C3_D50PH.py`（由 `run_C3_comparison.py` 複製修改）；新機器 `~/zt_dev/ho_fusion_v1/`、`~/venvs/drl`（torch 2.5.1+cpu）；輸出 `data/results/phase2/d50ph_C3_v1/`。
- 結果跑出後本規格不改；修改另開版本並揭露。
