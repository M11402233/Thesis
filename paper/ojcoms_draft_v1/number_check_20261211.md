# 初稿數字核對（2026-12-11）

對象：`main.tex`（12-11 02:45 UTC 版）對 `docs/thesis/thesis_v13.md`。未修改初稿與論文。

## 核對範圍與結果
- 核對：摘要、內文、7 張表之數字；6 張數據圖（目視）。
- **表格與內文之數值未發現抄錯。** 問題在數字之歸屬、條件與描述（下列）。
- 論文中沒有、另查來源且相符者：44.4 %／0.24 %（`E35_results.md`）；逐 seed 降幅 61.4–71.2、64.4–70.7、22.5（由 `e38_wide/report.json` 重算）；前 10 秒（`game_core_hf.py` K_PLUS）；6,795 候選（`E33_stage2_psro_spec.md`、`e33_stage1.py`）。
- 未核對：參考文獻書目、架構圖、論文數字是否等於腳本原始輸出（上列重算者除外）。

## A. 必改（寫錯或會誤導）

| # | main.tex 行 | 現文 | 實際 | 建議 |
|---|---|---|---|---|
| A1 | 180、183、399 | 防禦存檔與上限判定用 **training seeds** | E31／E33 用**每 fold 一個驗證 seed**（6 訓練／1 驗證／1 保留；`E33_stage2_psro_spec.md` §2、§2a；`defender_pair.split`）。R 之短名單才用訓練 seed | 改為 validation seed。`thesis_v13.md` 5.3、5.9 同樣寫訓練 seed（沿自 E30 v1 設計），也要改 |
| A2 | 51、205 | held-out seeds "were read once, after the decision rule had been written down" | 同一批 4208–4215 被 E32、E33、E35 v2、E36-L、E38 先後讀取；E36-L、E38 是看過 E33 新 seed 結果後才設計。圖 8 標題 "(read once)" 同 | 改為每項分析在其規則寫定後讀一次，並明寫這批 seed 重複使用、後兩項為事後分析 |
| A3 | 183 | UR ＝ SR ＋ 「向下」方向規則；"UR knows that the attack direction is downward" | 只有起點是 R-down。各輪自**五族**（含 two-sided、level、up）重選，門檻 τ 亦可調（`E32_rule_baseline_spec.md`、`E33_stage2_psro_spec.md`） | 改寫為起點向下、各輪自五族重選 |
| A4 | 337、圖 6、396 後半 | 稱 UR、LP | 這兩處是**更新前**版本（E32 之 R-down、E31 之 TL⁺），不是 V-F 以 PSRO 更新者 | 各加一句：此處為交替訓練前之版本 |
| A5 | 401 | "With UR's 13.56–13.87 ms, about 1.9% of the 1-s period" | 1.9 % 是 **LP**（V＋L 18.7–18.9 ms） | 將百分比移到 LP 句後 |
| A6 | 300 | 不等待之規則損失 14.1–14.8 %、攻擊者 76–78 % 被准入 | 只限**刪 1 個 UE**；圖 5 顯示刪 4 個時被准入 7.7 % | 加 "for one deleted UE" |
| A7 | 圖 7 上方文字 | "One marker = one **held-out** seed" | 四個面板含開發 seed 與 12 UE | 改圖內標題（來源 `scripts/deck/figs_v129.py:31`，由 `render_paper_figs.py` 加替換） |
| A8 | 367（表 VI 註） | 全表為 "opportunity windows shared by all defenses" | 兩列 extended range 用**各攻擊者自身**之機會窗（`E38_wide_range_spec.md`） | 註明該兩列分母不同 |

## B. 建議改

| # | 行 | 問題 |
|---|---|---|
| B1 | 203 | 寫「每個 run 都檢查窗完整性」，但未揭露 D-50PH 之 **K4（窗末事件歸屬）未通過、接受為已知偏離**（thesis 附錄 A.3 第 6 點） |
| B2 | 66 | OJCOMS 2026 之 AF 1.2–1.5，thesis 4.0.4 仍標【待核對原文】；投稿前需對原文 |
| B3 | 167 | 寫 handover inconsistency → rejected；主版本 v2.1（EAL）下 D2 是 **hold**（thesis 4.4.0（二之二）） |
| B4 | 378 | "LP flagged the attacker's report in 6.2%"：原量為「被標記**並改導**」 |
| B5 | 275 | "31 false violations"：原量為 31 個**窗** |
| B6 | 圖 6 | 右側面板 "two-sided rule" 標籤壓到中間面板，下方 x 軸文字被裁掉 |
| B7 | 圖 7、表 VI | 圖有 "12 UEs, recalibrated" 面板，內文與表未說明（LP E 最低但 0/8 守住上限） |

## 處理（2026-12-11，使用者同意「要」）
- 已改 main.tex：A1–A8、B1、B3、B4、B5、B7；圖 6、圖 7、圖 8 重畫（`render_paper_figs.py` 只加標籤替換）；main.docx、overleaf zip 重建。
- thesis_v13.md：5.3、5.9 之「訓練 seed」改為選模 seed（E31 起為驗證 seed）；改前備份 `thesis_v13_before_papercheck_20261211.md`。
- 未處理：B2（需核對 OJCOMS 2026 原文）。修改前之初稿備份於 scratchpad `draft_backup_20261211/`。

## 第一、二輪改寫（2026-12-11，使用者同意 A+B 後）
改前備份：`/tmp/claude-1000/s/479913356640/scratchpad/draft_backup_20261211/main_before_round12.tex`

第一輪（讀者進入方式）
- 標題改為「Catching the Falsified Report Is Not Enough: A Decision-Level Evaluation of KPM Verification in Non-Public O-RAN」，舊標題保留在註解。
- 摘要改以「抓到不等於選對」開頭（247 字）；放入 last-record 結論，並附「最遲晚一窗為假設、未量測」；學習型攻擊者那句加上「也看得到前一窗 peer median」。
- 引言第二段新增弱攻擊例子（說謊的 cell 仍可能最快，8/8 開發 seed）。
- 相關研究段改寫差異：Alimohammadi 已含受攻陷的 E2 節點與丟棄政策，Rogue Cell 已量導流增益；兩者都沒量丟棄後的選擇與連帶損失。
- 四項貢獻改為：抓到不等於選對 → 各參照的盲點 → 誰被連累 → 學習型攻擊者下的剩餘保護。寬範圍結果標為探索性。
- INVARAN：補上 ownership 與成員一致性的差別。

第二輪（數字收乾淨）
- Table VII 分母：E33 共同窗與各自機會窗差 ≤0.10 百分點（每 seed 899–900 窗；`e33s2_final/report.json`、`e33s2_newseed/newseed_report.json` 的 `E` 對 `E_own.E`）；E38 每筆評估也是 899–900 窗（`e38_logs_eval.tar.gz` 的 `lure_opp`）。所以 20.5% 和 81.8% 可比，表註已寫明。
- 圖 2 註明帶狀區是 8 個 seed 平均的最低到最高，不是信賴區間；各漂移率下 peer 的最低 seed 都高於 self 的最高 seed（`d50ph_attacks_v1/summary.json`），所以逐 seed 都較高。
- 圖 6 註明線是 8 seed 中位數、沒有帶狀區，文中的 8/8 是逐 seed 計數。
- 逐窗重放與寬範圍兩段、對應圖說都標為探索性（事後設計）；圖 7、圖 8 加上攻擊者看得到 peer median。
- 討論與結論：寬範圍的 62–68 點改標為探索性、防禦未重訓；主結論改用 held-out 的 20.5→12.4–12.9%。
- 表 II 加註：重列真實 UE 的盲點 92.1%／90.7%，讓摘要的約 91% 有表可回查。
- 摘要數字的出處：×0.9–×0.7 的 8/8 → 圖 6 與 §VII-E；誘導率幾乎不變 → 表 III；約 91% → 表 II 註；0.11%／25.9% → 表 V、圖 5；20.5、12.4–12.9、0/8、4/8 → 表 VII。

未解決
- 老師問的 slide 18：簡報 v1.36 第 18 頁是標準表，沒有陰影圖；需要確認老師看的是哪個檔案的哪一頁。

## 補充（2026-12-11 晚）：配對圖、minor 文字、文獻
- slide 57（v1.36）的陰影是 8 個 seed 的最低到最高，不是信賴區間。新腳本 `scripts/deck/figs_paired_v21.py` 從 `d50ph_v21_compare/v21.json` 逐 seed 重算，結果與 `summary.json` 的最低、最高、合併值逐一相同（有斷言）。輸出在 `data/results/phase2/d50ph_deck_figs_paired/`。
  - 配對差（v2 − v2.1，百分點）：刪 1 個 UE 時 3.3–19.0，2 個 2.4–15.9，3 個 1.9–15.4，4 個 1.8–15.9；每種情況都是 8/8 > 0。差距最小的是 seed 4202。
- 正文：EL→EAL 段補上「範圍重疊是 seed 之間的差異；配對後 8/8，差 3.3–19.0 與 1.8–15.9 點」。
- m1：補 τ_S=4 沿用舊資料凍結、沒有重新校準，乾淨誤報高於 0.5–2% 帶；peer 單獨觸發只標 low-trust。
- m5／m6：LSTM 本身已用 peer 殘差，方向只有兩種；剩下的優勢是不需要攻擊樣本，對自適應攻擊者沒有測。
- m12：「Rule floor」改為「Rule bound」，並寫明它限制的是最寬鬆的規則，不是 SR。
- m17：寫出四項檢查的內容（C1–C4）。
- m15：新增 Code and Data Availability 段（[DECISION]，URL 待填）。
- 文獻新增 ZTRAN（IEEE Wireless Commun. 31(2):66–73, 2024，已核對）、Pasqualetti 2013 TAC（卷期頁依記憶，待核）、Tramèr 2020、Gleave 2020、Henderson 2018、Agarwal 2021（後四篇書目取自 thesis_v13 參考文獻）。
- 未加：Moudoud & Cherkaoui（查不到發表處）、m4 TPR/ROC（需要重新分析）。

## 定位改寫：框架論文（2026-12-11 晚）

使用者定案：C-ZT 是處理多面向資安評估的框架（Q1 怎麼偵測、Q2 為什麼能跨方法結合、Q3 代價），不是要找最安全的方法。
- 題目改為 "C-ZT: A Zero-Trust Framework for Detecting, Combining and Costing Defenses Against KPM Falsification in Non-Public O-RAN"（舊題目留在 [DECISION] 註解）。
- 摘要重寫（249 字）、引言第 2 段改為三個問題、問題段改為框架＋Q1–Q3 對應章節、貢獻改為四項（框架／偵測／結合／代價）。
- 散在各段的事後設計、攻擊者資訊、未評估項目集中到新的 Section VIII Threats to Validity；Discussion 改為依 Q1–Q3 作答＋部署順序建議。
- 結果段：LSTM 比較改為「可替換的偵測模組」；LP vs UR 改為「迴圈不依賴更新機制」。
- 新增數字皆沿用原稿：6.9–18.9 ms（6.88–7.22／18.73–18.91）、41.9%→5.6–6.2%（UR 5.6、二側 6.2、LP 5.8）、333,847,917、97.8%。
- 無新實驗、無新數字。備份：scratchpad/draft_backup_20261211/main_before_framework_reframe.tex。

## B2 結案（2026-12-12）
Alimohammadi 2026（arXiv 2512.01596 PDF）VI-B 逐字："If the training set does not reflect the full diversity of legitimate operational conditions, the model may suffer from false positives or overlook slow, stealthy poisoning patterns." 正文 "notes that slow, stealthy poisoning may be missed" 符合。另：Table XI 50 UEs KPM Poisoning Detection avg 7.10 ms（其硬體）；V-B "Other mitigation policies were not evaluated"。

## 2026-12-13 E39–E41 併入（新增 §results-external、§results-order；摘要、貢獻、計算、討論、效度、結論）
| 正文數字 | 來源 |
|---|---|
| 表 tab:external 全部、1.5–1.9 %、12.4–13.1 %、0/8、8/8、0/8（drift）、1–3/8、×0.9 例外 6/8 | data/results/phase2/e39_external/judge_L2.txt、judge_xacell.txt（L2/L2.json、L2_xacell/L2_xacell.json）|
| 乾淨誤報 1.65／1.37／8.44 %、lift 0.800／0.514／−0.056 | e39_external/L1.log 末段（L1/L1.json）|
| 68 %、−8 %、−36 %（seed 4208）| e39_external/xa_drop_diag.txt（6931/10242；median −0.083、−0.364）|
| S1／S2／S3／S4／Q1 全部數字、3/8、8/8、5/8、8/8 | e39_external/judge_E41.txt（E41/E41.json）；98.4–100 %、85–96 %、late 87–100 % 由 E41.json 直接計算（本檔 12-13 指令）|
| 7.21–7.72、14.06–14.97、18.71–19.75、3.55–3.69、11.72–12.08、28.53–32.62 ms；負載 0.16 | e39_external/E40.log 末段、E40/run{1,2,3}.json environment |
| 事後修訂（Q2 改誘導率、X-A cell、§3.4 並列規則） | docs/thesis/E39_E41_framework_validation_spec.md §1.7、§3.4 |
舊 M2 之 6.88–7.22／13.56–13.87／18.73–18.91 ms 已由 E40 同批重量取代（規格 §2：SR／UR／LP 同批重量，不沿用 12-08）。摘要 247 字。

## 2026-12-13 AI 審稿修正（備份 backup/main_before_aireview_20261213.tex）
- 摘要：「without excluding」→「at most 0.11 %」（E35 0.11 %／E41 0 %，正文 §results-order 說明兩者口徑）；護欄改為「以最寬鬆規則為界」；加入 LP 0/8、UR 4/8；「matched」→「no advantage」；X-A 改為「our re-implementation」並給 14.8→1.8 %；刪「as the original design does」。摘要 248 字。
- Alimohammadi（arXiv 2512.01596v2 §IV-B、§V-B，web-fetch 逐字核對 12-13）：三種回應（丟棄資料、封鎖來源 E2 節點、回報管理者），依政策選擇；實驗只評估丟棄。相關工作與 §results-external 依此改寫。
- 刪「sufficient one」「should come first」「helps only if」；新增 Discussion「Why a framework rather than one detector」（評估組合、不搜尋最佳、不宣稱最佳性）；部署順序改為「候選第一層」並註明 S1 含換手證據、5/8 與 8/8 之差；效度：4216–4223 只確認 E30 v2 凍結評估所含主張。

## 2026-12-13 題目改為「From Detection to Decision: KPM Verification, Defense Composition, and Cost Evaluation in Non-Public O-RAN」（使用者；框架為方法、過程為貢獻）
備份 backup/main_before_title_20261213.tex。C-ZT 只留在系統描述（Introduction 括號、Architecture、圖說）；貢獻 1 改為 detection-to-decision evaluation process；貢獻 2–4 標題改 KPM verification／Defense composition／Cost evaluation；數字未變。摘要 250 字。

## 2026-12-13 名單攻擊結果寫入、壓縮至 14 頁（Word，LibreOffice 轉 PDF 計：16→14）
備份 backup/main_before_L2list_compress_20261213.tex。新增 tab:extlist 與 External 節「List attacks」段（來源 judge_L2_list.txt）；貢獻 2、3、Q1/Q2 討論、結論、validity 同步。刪減：引言合併、相關研究、各節冗句、圖說、表註；數字未改（另刪除 Table I 表註之重述，正文仍保留 92.1/90.7）。

## 2026-12-13 外部偵測器段補 §1.7 規則結果（judge_L2.txt「§1.7 Q2 by lure」：X-A vs drop 6 情境皆 8/8；X-R 6/8 僅 x0.6、2%；X-L 最多 4/8）

## 2026-12-13 TS 37.340 與兩篇相關文獻
- 第 109 行：錨點補充「EN-DC 主節點持有 UE 唯一 RRC 連線、發起 SN Addition」，引 TS 37.340 V17.8.0 §3.1、§4.2.1、§10.2.1（已自 ETSI PDF 原文核對：§3.1 Master node 定義、§4.2.1 "single RRC state, based on the MN RRC"、§10.2.1 "initiated by the MN"）。
- Related work 加 c-ANEMON（Suárez-Varela & Lutu, ICMLCN 2025, arXiv:2504.14686）與 ZT-LA（Barker et al., INFOCOM 2027 accepted, arXiv:2612.17018）；作者、venue 取自 arXiv abs 頁。
- 無數字變動；docx 14 頁。

## 2026-12-13 依 E42 C1 改寫錨點說法（使用者：「依 C1 改寫期刊稿的說法」）
- 參照 R(t) 改為「核心網記錄為連線中之已登記 UE 名單（split gNB 下 CU-CP 亦持有）」；初始歸屬改稱 initial attachment cell 紀錄；LTE eNB 只描述為模擬之 EN-DC 拓樸、驗證器不用。刪除 TS 37.340 句與參考文獻（同日稍早加入者）。
- 新增數字（Premises）：24 seed 全部窗連線名單 = 已登記母體、改用後計數不變（E42 K0／C1 vs A，`data/results/phase2/e42_anchor_free/judge_E42.txt`）；C2 下刪除 UE 之報告准入 98.9–99.9 %（held-out，S1，del4／del1）。
- Fig. 1 改由 `scripts/paper_figs/arch_paper_c1.py` 產生（碩論之 arch_formal.py 未動）；備份 `backup/fig_architecture_before_C1_20261213.png`、`backup/main_before_C1_20261213.tex`。
- 摘要 249 字；docx 14 頁。

## 2026-12-13 m4（逐窗 TPR）
| 稿中數字 | 來源 |
|---|---|
| tab:tpr 全表（held-out，clean 0.012/0.012/0.017/0.014；×0.6 0.005/0.116/0.531/0.813 等） | data/results/phase2/m4_tpr/m4_tpr.md（scripts/paper_figs/m4_tpr_table.py；讀 e39_external/L1/L1.json） |
| ×0.6 lift −0.007（M4）、−0.056（M0 SR 之 S_i，乾淨 9.3%） | L1.json results.M4_peer_log2 / M0_SR_Si 之 step_x0.6\|lift |
| 備註 | 原句把 −0.056 歸給「peer check」，已更正；TPR 與 lift 為同源（lift ≡ rate − clean_fpr），非獨立驗證 |
