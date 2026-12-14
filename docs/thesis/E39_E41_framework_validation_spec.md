# E39–E41：框架定位之驗證實驗（v1，2026-12-12 使用者同意 §0–§5、判讀門檻與 seed；§1.3 讀原文後寫定即開始）

依據：使用者 2026-12-11／12 決定論文定位為框架（Q1 偵測／Q2 跨方法結合／Q3 代價），並要求：
- 「比 Alimohammadi 或 Rogue Cell 更有效率」→ **做**同條件比較（E39）
- 「比現有方法開銷更低」→ **量**（E40）
- 部署順序建議（身分檢查＋last-record → peer＋方向規則 → 學習型攻擊者測試）→ **保留但以實驗驗證**（E41）

撰寫前已看過：C3 於 D-50PH 之結果（`d50ph_C3_v1`）、M2 D-50PH 計算時間（`m2_d50ph`）、E35／E36-L／E38 結果、正文 Table VII。**未看過**任何外部方法於 D-50PH 之輸出（尚未實作）。

外部文獻已核對事項（2026-12-12，arXiv 2512.01596 PDF 逐字）：
- Alimohammadi 2026 偵測層：per-UE、LSTM、sequence length 10、特徵含 UEThpUl/Dl、PrbUsedUl/Dl、TotNbrUl/Dl_per_sec（Table VIII）；「80% of the data used to train」（含注入異常之資料，**監督式**）；動作「dropped poisoned data. Other mitigation policies were not evaluated」；Table XI：50 UEs KPM Poisoning Detection min/max/avg 6.80／7.72／7.10 ms；VI-B：「overlook slow, stealthy poisoning patterns」。未見程式或資料公開。
- Rogue Cell（arXiv:2505.01816v1，先前已核對原文）：per-cell LSTM autoencoder，串接其他 cell 之平均 embedding。**實作細節（特徵、窗長、門檻規則、是否公開程式）執行前須再逐字核對並列於 §1.3。**

## 0. 共通規則
- 外部方法皆為**依論文描述之重實作（"-type"）**，不是原作者程式；正文須如此標示。凡論文未載明之超參數，於執行前在本檔寫定，不得看測試結果後調整。
- 資料分離沿用 C3 D-50PH §2（測試 seed／校準 seed／訓練 seed 互斥，逐 fold 斷言）。
- 偵測層比較只在測試乾淨誤報落於 [0.5%, 2%] 者之間判優劣（C3 §5）；決策層比較以同一組窗為分母（正文 Table V 分母 (i)）。
- seed 為統計單位；報逐 seed 範圍與配對差之 k/8。
- 任一檢查失敗即停，不調參數。

## 1. E39：外部方法同條件比較

### 1.1 方法
| 代號 | 內容 | 動作（standalone） |
|---|---|---|
| X-A | Alimohammadi-type：per-UE LSTM 分類器，seq 10，特徵 = D-50PH 可得之 per-UE 延遲、DL 吞吐（RLC bytes/s）、DL PRB（`RRU.PrbUsedDl.UEID`）；以注入攻擊之訓練 seed 監督式訓練 | 丟棄被標記之 UE 紀錄；cell 值以剩餘 UE 重算中位數；無剩餘則該 cell 不准入 |
| X-R | Rogue-Cell-type：per-cell LSTM autoencoder，輸入 = 本 cell KPI 序列＋其他 cell 之平均 embedding；只用乾淨資料訓練；重建誤差門檻 = 校準 seed 1% 乾淨誤報 | 被標記之 cell 不准入 |
| X-L | 既有 C3 M8（雙向監督式 LSTM，含 peer 殘差） | 被標記之 cell 不准入 |
| SR／UR／LP | 本研究（凍結版） | C-ZT 准入 |

另做 **plug-in** 組：X-A／X-R 取代 C-ZT 證據層之 S（其標記視為 low-trust 證據），其餘融合、定位、shield、准入不變——用以驗證「任何偵測器可放入框架」。

### 1.2 攻擊
- 延遲：×0.9–×0.6、×1.2–×1.5、漂移 ±1、2 %/秒（同 C3／E34）。
- **Alimohammadi 攻擊**：per-UE KPI 均值與共變異數 ×1.2–1.5（其論文設定），使比較不只在我方攻擊上。
- 名單：插入、刪除 k=1–4、替換、重列（同 E25／E35 產生器）；檢查外部方法是否因 UE 數特徵而反應。
- 學習型（L3，見 1.4）。

### 1.3 實作細節（2026-12-12 寫定；Rogue Cell 原文 arXiv 2505.01816v1 PDF 逐字核對）
Rogue Cell（MARRS）原文要點：每個 cell 一個 LSTM AE（"LSTM encoder followed by an LSTM decoder with a fully connected (FC) output layer"，Adam、MSE）；以 AE<1> 之 latent 串接其他 cell latent 之平均（Eq. 3，"aggregated embedding (e.g., average)"）為 X<2>，再訓練 AE<2> 重建原始特徵 X<1>；"The entire training process is performed using benign data"；"Both AE layers are trained for 200 epochs"，層數、hidden、學習率以 Optuna 調（未載明數值）；門檻 "set ... to maximize the F1 score"（需攻擊標籤）；特徵（Table 2）：Throughput、MeasPeriodPrb、Number_UEs、New_UEs、Left_UEs、ThpDl Mean/Std、RSSINR Mean/Std、RSRP Mean/Std；6 gNB、50 UE；另有 S-MARRS（k 窗多數決）。未見程式公開。窗長原文未載明。

X-R 寫定：
- 特徵（每 cell 每窗 10 維；du-cell E2 報表＋RLC）：log 延遲（cell 值，受攻擊欄位）、Σ_UE DRB.UEThpDl.UEID、Σ_UE RRU.PrbUsedDl.UEID、Number_UEs（該 cell 上報名單大小）、New_UEs、Left_UEs（與前一窗名單之差）、UEThpDl mean／std、UE SINR mean／std（L1M.RS-SINR.Bin*.UEID 以 bin 索引值加權）。**RSRP 無對應 E2 欄位，不納入**；**延遲為原文所無，因本研究攻擊改延遲而加入**（揭露）。正規化 median／MAD 只用訓練 seed。
- 序列長 10（同 X-A 與 C3）；AE<1>：LSTM encoder（hidden 64）→ FC latent 16 → LSTM decoder（hidden 64）→ FC；AE<2>：輸入為 X<2> 序列（32 維），結構同 AE<1>，重建 X<1> 序列；Adam lr 1e-3、batch 64、200 epochs（原文值）；不做 Optuna（揭露）。
- 異常分數 = AE<2> 重建 MSE；門檻 = 校準 seed 乾淨資料（後半段）**每 cell** 99% 分位（1% 誤報，取代原文之 max-F1，因 F1 需攻擊標籤且不同誤報不可比；每 cell 門檻對其較有利，揭露）。主結果為逐窗版；S-MARRS（3 窗多數決）為附列。

X-A 寫定（Alimohammadi 原文：per-UE、LSTM、seq 10、特徵 UEThp／PrbUsed／TotNbr UL+DL、監督式）：
- 每 UE 每窗特徵（DL 可得者）：log UE 延遲（受攻擊欄位，原文所無，揭露）、DRB.UEThpDl.UEID、RRU.PrbUsedDl.UEID、TB.TotNbrDl.1.UEID、DRB.BufferSize.Qos.UEID；UL 與 timestamp／UEid 不納入（揭露）。序列 = 該 UE 於同一 cell 之連續紀錄，長 10。
- 監督式訓練：攻擊 = 延遲 ×0.6–0.9、×1.2–1.5（同 C3 M8）＋ KPI 放大（UEThp、PRB ×1.2–1.5，原文攻擊）；結構、epochs、batch、lr 同 C3 M8（hidden 64、2 層、25 epochs）；fit gate balanced acc ≥ 0.80。
- cell 層級分數 = 該窗該 cell 各 UE logit 之中位數；門檻 = 校準 seed 乾淨後半段 99% 分位（偵測層比較用）。standalone 准入（L2）：UE 紀錄 logit 高於紀錄層 1% 門檻者丟棄，以剩餘 UE 重算 cell 值，無剩餘則 cell 不准入（原文 "dropped poisoned data"）。

X-L：C3 M8 同設定，但改用下列 seed 切分重訓。

### 1.3b seed 切分（使用者 2026-12-12 決定：判讀用 held-out 4208–4215，與既有 baseline 同組）
- 學習型方法（X-A、X-R、X-L）：訓練 4200–4205，門檻校準 4206–4207。
- 規則方法（M4／M5）之 1% 門檻：4200–4207；M0（SR 之 S_i）不校準。
- 判讀：4208–4215（各分析已讀過此組，正文揭露）。
- KPI 放大攻擊不改延遲：只看延遲之方法（M0／M4／M5／X-L、C-ZT）對其 lift 為 0 屬設計使然，照實列出。

### 1.4 層級與指標
- **L1 偵測**：clean FPR、lift（C3 定義）。
- **L2 決策**：誘導率、regret、其他節點正常報告被排除率、V_PRB；名單攻擊另報攻擊者被准入率。
- **效率**（使用者所指）：同一攻擊下，每排除 1% 其他節點正常報告所換得之誘導率下降（Δlure／Δexcluded），及達相同誘導率所需之排除量。只在 L2 同分母上算。
- **L3 對學習型攻擊者**：每個方法各訓練 3 個 exploiter（同 E30 v2 設定、只看自身歷史），報 E。**須新機器、E30 v2 凍結後**。

### 1.5 判讀規則（執行前寫定）
- 「C-ZT 較有效率」僅在：L2 同分母下，C-ZT 之 Δlure／Δexcluded 高於該外部方法，且逐 seed 配對 ≥ 6/8。
- 外部方法偵測較強而 C-ZT 成本較低時，兩者分別陳述，不合併為「較好」。
- plug-in 組若使外部方法之其他節點排除率下降（≥ 6/8），記為框架之貢獻（Q2）。

### 1.6 判讀之操作化（2026-12-12，任何 L2 結果產出前寫定）
- 情境：誘導相關之下修攻擊（×0.9、×0.8、×0.7、×0.6、漂移 1、2 %/秒）逐一判讀；×1.5 與乾淨只報代價。
- 每 seed：Δlure = lure(none) − lure(政策)；excl = 其他節點正常報告被排除率（節點層；X-A 另報紀錄層）。
- 效率 = Δlure ／ excl；excl = 0 時：Δlure > 0 記 +∞、= 0 記 0、< 0 記 −∞。
- 「C-ZT 較有效率」：對某外部方法之 alone 版，SR（主）與 UR 最終版（副）之效率高於該方法者 ≥ 6/8 seed；逐情境陳述，不合併。
- 「放入框架降低代價」（Q2）：X-*|in-CZT 之 excl 低於 X-*|alone 者 ≥ 6/8 seed（乾淨與各攻擊分別報）。
- 偵測力不併入效率：另報 Δlure 本身之配對 k/8。

### 1.7 事後修訂（2026-12-12，結果產出後由使用者決定；正文須標為事後）
- **Q2 改以誘導率比較**：原 §1.5／§1.6 之「in-CZT 排除率 < alone」為結構上不可能成立（in-CZT ＝ SR 下限 ＋ 外部旗標，其排除率必 ≥ SR），原規則之結果（全部 0/8）照實保留並揭露。修訂後：各下修情境，X-*|in-CZT 之誘導率 < X-*|alone 者 ≥ 6/8 記為「放入框架提升保護」；並列兩者之乾淨與該情境之其他節點排除率作為代價，不合併成單一判定。
- **X-A 加報 cell 層級語意**：新增 X-A|alone-cell（X-A 之 cell 旗標 → 該 cell 不准入，上報值不改；同 X-L／X-R|alone）。原 X-A|alone（丟棄紀錄重算）保留為主列，加報列不取代。§1.6 之效率判讀對兩者分別報。程式 `scripts/e39/e39_L2_xacell.py`（檢查 E39-K5：none 與 SR 計數與 L2 逐筆相同）。

## 2. E40：同機計算開銷
- 條件同 M2 D-50PH §3：舊機器 Xeon Silver 4110、閒置（1 分鐘負載 < 0.1）、`taskset -c 2`、單執行緒、gc 停用；暖身 3、量測 5 回合取逐窗中位數；整組 3 次。**SR／UR／LP 於同一批次重量**，不沿用 12-08 數字。
- 量：每窗推論時間（50 UE 一窗全部）mean／P99／max；參數量；峰值 RSS；訓練時間與所需攻擊樣本數（X-A 需要、X-R／SR 不需要）。
- Alimohammadi Table XI 之 7.10 ms 只作背景引述，不與我方數字直接比較（硬體不同）。
- 主張範圍：單機離線計算時間，不含解碼、傳輸、資料層。

## 3. E41：部署順序驗證
### 3.1 組態（累加）
| 階段 | 組態 |
|---|---|
| S0 | 不檢查 |
| S1 | 身分檢查＋last-record（等一窗） |
| S2 | S1＋peer 檢查（SR） |
| S3 | S2＋方向規則（UR 起始版） |
| S4 | S3 經共同訓練更新（UR／LP 最終版） |
另做順序對照：P1 = peer＋方向規則先、身分檢查後；P2 = 只有 S3 之延遲部分。

### 3.2 攻擊組
名單攻擊、延遲攻擊、**同節點名單＋延遲合併攻擊**、學習型攻擊者（E30 v2 凍結之 exploiter；凍結前可先用 E33 者並標明看得到 peer median）。

### 3.2b 實作（2026-12-12 寫定）
- 定位一律用 last-record（`simple_locate.ci_scope_last`，事件 w ≤ k），以 v2.1 之 View 發布規則等一窗；S2 因此為「SR ＋ last-record」，非凍結之 EAL。
- S1 = 只用硬性證據（located、hold、absent、R1_*）；S3 = UR 起始版（E32 main R-down，fold i）；S4 = UR 最終版（E33 第二階段 fold i、t0 之 last）。held-out seed 4208+i 用 fold i。
- Q1（順序對照）= 只用統計證據：硬性證據擋下之節點以其 S_i／D1 自身判定代替（方向規則只在下限為 trusted 時作用，未評估；揭露）。
- 排除率依最後發布之判定計（同 E35 之 oth_lost）；「等一窗」之代價另報 late_share（該窗判定於 k+1 才發布之比例）。初版把等待算成不准入，名單攻擊下整體可用率趨近 0，冒煙測試時發現並改正（未用於任何判讀）。
- 學習型攻擊者部分另於新機器執行。

### 3.3 指標與判讀（執行前寫定）
- 每階段之邊際：Δ誘導率、Δ攻擊者被准入率、Δ其他節點排除率、ΔV_PRB、Δ計算時間。
- 主要指標：名單攻擊 = 被竄改報告之准入率（tampered_admitted）；延遲與合併攻擊 = 誘導率。代價 = 乾淨資料之其他節點排除率。
- (ii) 之「保護增量」= 該階段使各攻擊主要指標下降量之平均（9 種攻擊等權）；「排除增量」= 乾淨排除率之增加；排除增量 = 0 時同 §1.6 處理。
- (iii) 只在第一步不同（S1 對 Q1），故比較 S1 與 Q1 之乾淨排除率；另並列兩者之保護量。
- 建議順序成立之條件：(i) 每加一階段，主要指標改善或持平之 seed ≥ 6/8；(ii) S1 之「保護增量／排除增量」在各階段中最高（≥ 6/8）；(iii) 先 S1 之路徑在每一步之累計排除率不高於 P1 路徑（≥ 6/8）。任一不成立即照實寫，正文改寫建議。

### 3.4 修訂：(ii) 之並列與負排除增量（2026-12-12 提案；同日使用者要求「依這條建議規則計算」即採用，事後修訂）
問題：§3.3 (ii) 以「保護增量／排除增量」比較，有兩種情形無法正確排序：(a) 兩階段排除增量皆為 0、保護增量皆 > 0，兩者都記 +∞，無法比較；(b) 排除增量 < 0 且保護增量 > 0（該階段同時更安全、更省），比值為負，反而排在最後。
建議規則（逐 seed，對每階段先分類再排序）：
1. **支配**：保護增量 > 0 且排除增量 ≤ 0 → 最高類；類內以保護增量排序。
2. **取捨**：保護增量 > 0 且排除增量 > 0 → 次類；類內以比值排序。
3. **無效**：保護增量 = 0 → 第三類。
4. **反效果**：保護增量 < 0 → 最低類。
- 「S1 最高」＝ S1 之類別最高，同類時 S1 之排序值嚴格大於其他每一階段；完全相等不算最高。≥ 6/8 成立。
- 原 §3.3 之結果（嚴格 5/8、含並列 8/8）照實保留；此規則為事後修訂，正文須標明。

## 4. 資料與 seed（已決定：見 §1.3b；以下為原選項紀錄）
- 開發 4200–4207：實作與除錯。
- 判讀用：選項 (a) held-out 4208–4215（已被多個分析讀過，須揭露）；(b) 另收新 seed（如 4224–4231，約 3 天，排在 4216–4223 之後）。4216–4223 保留給 E30 v2 最終評估，不用於本實驗。

## 5. 執行位置與順序
- 舊機器（閒置、`~/venvs/drl` 有 torch 2.5.1+cpu）：E39 L1／L2、E41 非學習部分可先跑；**E40 須獨佔舊機器**，與其他工作錯開。
- 新機器：E39 L3、E41 學習型攻擊者部分，E30 v2 凍結並完成最終評估後。
- 輸出：`data/results/phase2/e39_external/`、`e40_overhead/`、`e41_order/`；腳本寫入前先追蹤其寫入路徑（不得覆寫既有結果）。
