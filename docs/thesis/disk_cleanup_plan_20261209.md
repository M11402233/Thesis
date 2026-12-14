# 新機器磁碟盤點與處理建議（2026-12-09；只盤點，未刪任何東西）

新機器根磁碟 295 GB，已用 182 GB、剩 98 GB。4216–4223 收集中，其暫存 `_work_*` 上一批最後合計 76 GB（輸出約 12 GB），預估再占 ~88 GB；餘裕約 10 GB。已啟動 `~/zt_dev/diskwatch.sh`（10 分鐘一次，剩 < 20 GB 寫 `~/zt_dev/diskwatch.alert`）；本機另有 15 分鐘一次之提醒（剩 < 30 GB）。

## 不要動（現行論文與進行中工作）
`ues50_ph_r11_seeds` 12 GB（D-50PH 主資料）、`ues50_ph_r11_heldout_seeds` 12 GB、`ues50_ph_r11_final_seeds`（收集中）、`ues12_ph_r11_seeds` 2.8 GB（D-S12）、`d50ph_r12a_prefix*`／`ds12_r12a_prefix` 約 3 GB、`data/results`；`~/zt_dev/e33`（8.3 GB，E33 之模型與評估原始輸出，**不在 repo**，正文數字來源）、`e33s2`（1.9 GB）、`defpair2`、`fu`、`e30v2`、`psro_*`；`venvs`、ns-3 之 r11 樹。

## A. 30 UE 時代之資料（正文已不用 30 UE；CLAUDE.md 標診斷用或已停止）約 58 GB
| 路徑 | GB |
|---|---|
| ues30_ho_r8c_seeds（診斷用，已停止） | 15 |
| ues30_ph_r11_seeds_interrupted_20261123 | 14 |
| ues30_ho_r8d_seeds | 7.0 |
| ues30_ho_r8_seeds（診斷用） | 6.3 |
| ues30_p_r9_seeds／r9g13_seeds／r10_seeds | 各 5.0 |
| ues30_ho_r8b_diag、ues30_ph_r11_seeds_stopped | 1.2 |
正文與結果文件中皆無引用；程式碼中仍有舊實驗腳本之路徑字串。

## B. 驗證與診斷（小、可能仍被舊結果引用）約 23 GB
r11c_ho 8.0、r11c_causal 4.4（「附帶損失之因果」相關，**先確認是否為正文之來源**再動）、r7_validate 2.2、d30h_memdiag 2.0、pilot_d50 1.2、game_stage3 1.1、r10_validation 0.85、ues50_ph_r11_seeds_stopped 0.8、r10／r11 trace 系列約 1.9、r11_validation 0.3、scale_probe_ues100 0.2。

## C. 已備份之備份 12 GB
`old_machine_backup_20261120`（舊機器資料，已 sha256 驗證；CLAUDE.md 標保留至論文完稿）。

## D. 家目錄雜項（11-09～11-19 之診斷）約 14 GB
ai-ran 6.3（交接 zip 與 session 封存）、seq_diag_4200 2.4、crash4202_* 3.8、d30_ref 1.4；另 Chrome 快取 1.4（瀏覽器快取，可清）。

## 建議（皆需使用者同意；「論文完稿前不刪資料」之規定維持）
1. **現在不必刪**。收集期間不再放大檔進新機器。
2. **收集完成後**：4216–4223 之 `_work_*`（約 76 GB）依上次做法逐檔核對與 aux 相同後再刪——這一項最大、不需外接硬碟。
3. **投稿前若要再省**：A 類（58 GB）依序複製到外接硬碟、sha256 核對後，再由你決定是否刪；B、C、D 類同理，B 類先確認引用。
4. 外接硬碟需求：A＋D 約 72 GB；全部約 107 GB。
