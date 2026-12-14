# OAI 完整資料集（階段 C）規格 v0（2026-12-10；草案）

使用者 2026-12-10 決定：「我要做完整的 C，規格可以先寫，並開始測試完整的 DU 能不能跑起來；舊機器跑不起來就等新機器。」

**目前只授權**：寫規格（本檔）＋ 可行性測試（§3，F-1～F-4）。正式收集（§4 之後）須使用者確認本規格後才開始。

## 0. 目的與定位

- 目的：在真實 E2 介面（OAI ＋ FlexRIC，未修改之 E2SM-KPM 報告）上，建立與 D-50PH 對應之多 seed 資料集，使論文之 C（名單守恆）與 S（同儕共識）結果可在第二個平台上重現：乾淨誤拒、攻擊偵測、連帶損失。
- 取代現行 OAI O-1～O-4（1 CU、2 DU、1 UE、1 次 run；S 恆不可得、判定全為 abstain）之「介面接通」定位。
- **不宣稱**：與 ns-3 數值一致（延遲欄位語意不同，見 §2.3）；實體射頻行為；大於本規格之規模。

## 1. 對應 D-50PH 之目標與已知差異

| 項目 | D-50PH（ns-O-RAN） | OAI 目標 | 狀態 |
|---|---|---|---|
| gNB／DU 數 | 7 mmWave ＋ LTE 錨點 | 7 DU（同一 CU） | F-1 驗證 |
| UE 數 | 50 | 盡量接近 50；下限依 F-2／F-3 | F-2／F-3 驗證 |
| 換手 | FixedTtt 合法換手 | **很可能不可得**（見 §1.1） | F-4 驗證 |
| seed | 8（4200–4207），另 8 個新 seed | 8 次獨立 run（不同 UE 分配與流量排程），另 8 次保留 | — |
| 時長 | 301 s，分析 0–299 窗 | 同 | — |
| 觀測窗 | 1 s | KPM granularity 1 s | — |
| 錨點名單 | LTE eNB 之 RRC 名單 | CU 之 RRC 連線 UE 名單（測試台提供，假設可信） | 同 O-1～O-4 |

### 1.1 已知結構限制（rfsim 拓樸）

- L2a／O-1～O-4 之換手做法：UE 為 rfsim server、兩個 DU 為 client 連向它。一個 DU 只能連一個 server，故此法只適用 1 個 UE。
- 多 UE 之一般做法：DU 為 server、多個 UE 為 client。UE 固定在一個 DU，**DU 間不能換手**。
- 因此本 OAI 版本（`~/openairinterface5g` 1d479b2aa9，2025-03-26）上，「7 DU × 多 UE × 合法換手」預期不可得。若 F-4 證實不可得：
  - H 檢查、依換手事件之定位（EL／EAL、last-record）**不在 OAI 上評估**，正文明寫；
  - C 之名單守恆仍可評估（各 DU 名單聯集 vs CU 名單）；
  - S 之同儕共識可評估（7 DU，每窗 peer ≥ 2）。
- F-4（12-10）已證實不可得。**2026-12-11 使用者決定：修改 OAI rfsim**，規格見 §7。§5 之 H／換手定位改為「§7 之 R-3 通過後評估」。

## 2. 資料與欄位

### 2.1 拓樸
- CN5G：`~/openairinterface5g/doc/tutorial_resources/oai-cn5g/` 之 docker compose（複製至工作目錄後修改用戶資料庫，不改原樹）。
- RIC：FlexRIC `~/flexric_build_e2apv2_kpmv203_gcc13` 之 nearRT-RIC；xApp 以 `scripts/oai_o1o4/xapp_kpm_l2a.c` 為基礎（逐筆紀錄：收到時間、DU、UE、欄位值、欄位是否存在）。
- RAN：1 CU（不跑 e2_agent，L2a 已知 KPM 訂閱會使 CU 當掉）＋ 7 DU（各自 e2_agent）；UE 以 docker 容器執行 `nr-uesoftmodem`（同 O-1～O-4）。
- 每個 UE 一個 IMSI，CN5G 用戶資料庫須新增至所需數量（目前只有 001010000000001–004）。

### 2.2 seed 之定義
OAI rfsim 無 ns-3 之 RNG seed 概念。一個 seed ＝ 一組事先寫定之 (UE→DU 分配, 各 UE 流量排程, UE 加入／離開時間)，由 `numpy.random.default_rng(seed)` 產生並存檔；同一 seed 重跑之報告不保證逐位相同（OAI 即時執行），故**以存下之逐筆紀錄為資料**，之後之分析一律離線重放（同 O-1～O-4）。

### 2.3 欄位與語意差異（須揭露）
- 延遲：`DRB.RlcSduDelayDl`（OAI：最近 100 ms 平均），**不是**本文之有效延遲樣本；S 之尺度 s 須以 OAI 乾淨 run 重新校準（留一 run），不沿用 ns-3 之值。
- UE 身分：`ran_ue_id`（KPM v02.03 不含 IMSI）；C 之比對以 (CU 之 RRC 名單之 ran_ue_id／RNTI 對應) 為準，對應方式於 F-3 確認。
- PRB／吞吐量：記錄但驗證流程不使用（uint32 下溢已知，見 O-3c）。

## 3. 可行性測試（本次授權；不寫入正式結果）

工作目錄 `~/oai_c_feas/`（repo 外）；記錄 `docs/thesis/OAI_C_feasibility_log.md`。每項記錄：機器、負載、CPU／記憶體、成功與否、失敗之 log 片段。**任一項失敗即停並回報，不改參數硬讓它通過**（降規格須問使用者）。

| 代號 | 內容 | 通過條件 |
|---|---|---|
| F-1 | CN5G ＋ RIC ＋ CU ＋ N 個 DU（N = 4，再 7），無 UE | 每個 DU 收到 F1 Setup Response 與 E2 SETUP RESPONSE；穩定 ≥ 120 s；記錄 CPU／RAM |
| F-2 | DU 為 rfsim server，每個 DU 接 1 個 UE（N 個 UE） | 每個 UE 取得 IP；ping ≥ 120 s；每個 DU 每秒送出 KPM indication |
| F-3 | 每個 DU 接 k 個 UE（k = 2、4、…，直到失敗或資源上限） | 同 F-2；記錄可承載之最大總 UE 數與 CPU |
| F-4 | 多 UE 下之 DU 間換手是否可行 | 至少 1 個 UE 於多 UE 情境下完成 F1 換手且其他 UE 不斷線；預期不可得（§1.1） |

- 舊機器（4 核）先做；F-1 於 N=7 即失敗或 CPU 飽和導致 E2 報告中斷 → 停止，等新機器（使用者 12-10 指示），新機器上不得影響 E30 v2（只用非 E30 之核心，開跑前檢查 load）。
- F-1～F-3 只看「能否穩定產生報告」，不解讀判定。

## 4. 正式收集（待確認）
- 8 個開發 run ＋ 8 個保留 run，各 301 s；腳本與 seed 產生器於第一個 run 前凍結 md5。
- 每個 run 之完整性檢查：每窗每 DU 有報告（或明確記為缺報）、CU 名單每窗存在、UE 數與排程一致；不符之 run 記錄並重跑一次，再失敗即停並回報（不刪資料）。

## 5. 評估（待確認；沿用論文定義，不改判定程式）
- C：乾淨反例、插入／刪除／替換偵測（全場集合是否改變、是否定位、是否准入三層分開）、重列真實 UE 盲點。
- S：乾淨誤報、上下方向漂移與階躍之 lift（尺度以 OAI 乾淨 run 校準）。
- 決策重放：代理決策之誘導率與 regret（分母同論文三種定義）。
- H、換手定位：§7 之 R-3 通過才評估；未通過則不評估並寫明。
- 學習型防禦：觀測以 D-50PH 正規化，OAI 上屬分布外；是否評估另行決定。

## 6. 時程
- 可行性測試：12-10 起；結果回報後由使用者決定規模。
- 12-15 之論文初稿：OAI 節維持「介面接通」並於限制寫明 C 進行中；不放任何未完成之數字。
- 2026-12-11 使用者決定：新機器等 E30 v2 跑完（約三天）再用。rfsim 修改之開發與 2 DU 小規模測試在舊機器做（不碰新機器）。

## 7. rfsim 修改（多 UE 之 DU 間換手；v0 草案，2026-12-11）

### 7.1 問題
現行 rfsim 為一對多：server 把自己之發送送給所有 client，並把所有 client 之信號相加後收進來；client 只能連一個 server（`startClient` 只開一條連線，`simulator.c` 約 709 行）。DU 為 server 時，UE 只聽得到自己那個 DU，換手指令下達後收不到目標 DU（F-4）。

### 7.2 設計（建議：獨立之「通道中樞」行程，不改 gNB／UE 之 rfsim 程式）
- 新增一支行程 `rfsim_hub`（C，放 `~/oai_c_feas/hub/`，不改 `~/openairinterface5g` 原樹；O-1～O-4 用之建置不受影響）。
- hub 以 rfsim server 協定監聽；**所有 DU 與 UE 都以 client 身分連 hub**（DU client 模式 L2a 已驗證可用）。
- 每個時間區塊，hub 對每個 UE 送出「所有 DU 發送 × 該鏈路增益」之和，對每個 DU 送出「所有 UE 發送 × 增益」之和；DU 之間、UE 之間不互通。
- 鏈路增益矩陣 G[UE][DU]（dB）由設定檔給初值，可經 telnet／socket 指令於執行中改（模擬移動，使目標 DU 變強）。換手仍由 CU 之 `trigger_f1_ho` 觸發（同 F-4），不依賴量測事件。
- 時序：hub 為唯一時鐘；某一時間戳之輸出等所有 client 之該段輸入到齊才送（與現行 server 相同之鎖步）。
- 不加雜訊與衰落（同現行 rfsim 預設）；增益只用來讓 UE 能解出服務 DU 與目標 DU（同頻 7 個 cell 等功率相加時 SINR 約 −8 dB，預期解不出，故必須有增益矩陣）。

### 7.3 替代方案（不建議）
- 改 UE 端 client 同時連多個 DU server：每個 DU server 各有獨立時鐘，UE 須對齊多個時鐘，改動在 OAI 樹內，風險高。
- 換手時讓 UE 斷線改連目標 DU：取樣計數跳動，UE 須重新同步，不是正常 F1 換手流程。

### 7.4 驗收步驟（任一失敗即停並回報，不調參數硬讓它通過）
| 代號 | 內容 | 通過條件 | 機器 |
|---|---|---|---|
| R-0 | hub ＋ 1 DU ＋ 1 UE | UE 取得 IP；ping 120 s 0 % 遺失；KPM 每秒一筆 | 舊 |
| R-1 | hub ＋ 2 DU ＋ 1 UE，重現 L2a 之 F1 換手 | 換手完成、UE 不斷線（ping 遺失只在換手前後數百 ms） | 舊 |
| R-2 | hub ＋ 2 DU ＋ 2 UE（各掛一個 DU） | 兩個 UE 都取得 IP；ping 120 s | 舊 |
| R-3 | R-2 中對 1 個 UE 換手 | 換手完成、該 UE 恢復、另一 UE 不受影響（即 F-4 之通過條件） | 舊 |
| R-4 | 7 DU × 2 UE ＋ 一次換手 | 同 R-3；只看功能，延遲不解讀（舊機器超載） | 舊 |
| R-5 | 擴量至 7 DU × 約 7 UE／DU、多次換手 | 報告不中斷、延遲不被 CPU 灌高（判準於 R-4 後、開跑前寫定） | 新（E30 v2 完成後） |

- 每一步記錄於 `OAI_C_feasibility_log.md`；hub 原始碼與每次測試之 md5 一併記錄。
- R-3 通過前，論文與正文不提 OAI 之 H／換手。

### 7.5 須揭露之差異
- 通道為人工增益矩陣，非 ns-3 之 3GPP 通道；換手由 CU 指令觸發，非 A3 事件。
- hub 為本研究自寫之模擬器元件，正文須說明其行為（只相加、乘增益，不加雜訊），並說明它不改 DU／UE／CU 之協定行為。

### 7.6 工作量與風險
- 預估：hub 本體約 300–500 行 C（沿用 rfsim 之封包格式 `samplesBlockHeader_t`）；R-0～R-3 約 3–5 個工作天。
- 主要風險：(1) 多個 DU client 之時間戳起點不同，hub 須對齊；(2) UE 在換手時需同步到目標 cell 之 SSB，若 OAI nrUE 在 client 模式下不支援，R-3 會失敗——此時停下回報，不再往下改 nrUE。

## 8. v1 增補（2026-12-13；草案，待使用者確認後執行）

使用者與指導教授 12-13 決定：R-5 通過後收一組多 DU、多 UE 之 OAI 資料，使 peer 檢查有足夠同窗 peer；目的為確認驗證器 **online／offline 皆可用**。排程：**新機器 final2（4216–4223）收完後**才啟動任何 OAI 行程；在此之前只寫規格與腳本。同日決定拿掉 LTE 錨點（`E42_anchor_free_spec.md`）：本節 C 之參照一律為 **CU 端 RRC 連線名單**（= E42 之 C1 在 SA 下之對應），§1 表中「錨點名單」列改讀為此。

### 8.1 新機器環境（須使用者以 sudo 執行；目前新機器無 docker、OAI、FlexRIC）
| 步驟 | 內容 | 誰 |
|---|---|---|
| E-1 | 安裝 docker、`usermod -aG docker cindy` | 使用者（sudo） |
| E-2 | OAI 同一 commit `1d479b2aa9` ＋ L2a 之本地修改（`source_state.txt`），`-DENABLE_TELNETSRV=ON`、E2AP_V2、KPM_V2_03；相依套件 `build_oai -I` | 使用者跑 `-I`（sudo），其餘 Claude |
| E-3 | FlexRIC：同舊機器 `flexric_build_e2apv2_kpmv203_gcc13` 之 commit 與選項（新機器 gcc 11.4；若須 gcc-13 另裝） | 同上 |
| E-4 | CN5G docker compose（拉映像需網路）；用戶資料庫加 IMSI 至所需數量 | 使用者確認後 Claude |
| E-5 | hub：複製 `rfsim_hub.c`（md5 同 `hub/md5_r0r3.txt`）重新編譯；R-0 於新機器重跑一次（環境驗收） | Claude |
所有 OAI 行程以 `taskset -c 2-15`（P-core，isolcpus）執行，UE 容器 `--cpuset-cpus=2-15`，不用 ns-3 之預設核心。

### 8.2 R-5（腳本 `scripts/oai_c/r5.sh`、驗收 `scripts/oai_c/r5_check.py`、排程 `scripts/oai_c/ho_schedule_r5.py`）
**R-4 失敗原因之修正（程式查核）**：
1. 5 個 UE 無回覆：r.sh 只在 90 s 內附著才加路由 → r5.sh 逐一啟動、逐一等待（上限 300 s），附著即加路由；任一 UE 未附著即停（exit 5）。
2. 換手目標錯：`trigger_f1_ho` 不能指定目標，OAI `find_target_du`（`rrc_gNB_du.c:620`）一律選來源 DU 之**下一個 assoc_id**（循環）；且 R-4 之 `rrc_ue_id 1` 不是 hub UE 1（rrc_ue_id 依附著先後配發）。→ r5.sh 於每個 UE 附著時記錄 hub UE ↔ rrc_ue_id（每次須恰好新增 1 個 context，否則 exit 6），依 CU log 之 F1 Setup 順序預測目標，觸發前先開 UE→目標之增益（−10 dB），完成後對調；CU 回報之目標 PCI 與預測比對並記錄。

**分級**：R-5a = 7 DU × K UE（K = 2 起，通過再試 3、4…），每次 300 s、13 次換手（每 20 s 一次，hub UE 1–7 輪流）。**資料集規模 = 通過之最大 K**；K = 2 即不通過 → 停下回報，不調參數。

**通過判準（全部須成立；執行前寫定）**：
| 判準 | 值 |
|---|---|
| 全部 UE 附著 | N×K／N×K |
| 每個 DU 每秒一筆 KPM（穩定期 R_UP+10 至 R_UP+DUR−10） | 每個 DU ≥ 98 % 秒數 |
| ping 遺失（換手 UE 排除觸發前後 10 s） | 每個 UE ≤ 1 % |
| RTT 未被 CPU 灌高 | 每個 UE 之 RTT 中位數 ≤ 2 × R-0 平均（35 ms）= 70 ms |
| 換手完成 | ≥ 95 % 之排定換手 |
| 換手目標符合預測 | 100 % |

### 8.3 參照與可信輸入（拿掉錨點後）
- C（身分）：各 DU 名單之聯集 vs **CU 之 RRC 連線名單**；名單由 CU log（加 `time` 選項）之 UE context 建立／釋放／換手完成事件離線導出，為**測試台提供之可信輸入**（同 E42 C1 之前提：CU-CP 可信、現有 E2 不提供）。
- H／定位：換手事件取自 CU log（`Handover triggered`、`handover … complete`）。
- UE 身分對應：KPM 之 `ran_ue_id`／`gnb_cu_ue_f1ap` ↔ CU 之 rrc_ue_id；對應方式於 R-5a 第一個 run 檢查（不一致即停）。

### 8.4 online／offline 之定義與檢查（新增）
可宣稱之「online／offline 通用」只限以下三項：
| 代號 | 內容 | 通過條件 |
|---|---|---|
| ON-1 | 同一版驗證器程式碼（git commit 記錄）於 ns-3 離線重放與 OAI 即時執行 | 兩者皆跑完、無程式分支差異（只換資料來源類別） |
| ON-2 | OAI 即時判定 = 同一份紀錄（xapp.log 含收到時間）之離線重放判定 | 逐 (窗, DU) 完全相同；收齊規則（窗結束後等待 0.5 s，逾時之報告視為缺報）兩邊相同 |
| ON-3 | 即時處理時間 | 每窗處理 P99 < 1 s；逾時窗數記錄 |
**不宣稱**：OAI 上之偵測表現與 ns-3 一致。

### 8.5 正式收集與評估（沿用 §4、§5，補充）
- 規模：7 DU × K（§8.2），8 個開發 run ＋ 8 個保留 run，各 301 s；換手排程依 seed 產生（同 §2.2）。
- S 之尺度 s 以 OAI 開發 run 之乾淨資料校準（留一 run），τ_S = 4 不變；攻擊以離線注入（同 ns-3 之產生器）。
- **選項（待使用者決定）**：R-6 即時竄改——修改一個 DU 之 KPM 組裝點（正是威脅模型之位置）實際竄改，驗證即時偵測。須改 OAI 原始碼，工作量另估。

### 8.6 時程（預估，final2 收完起算）
環境 E-1～E-5 約 1–2 天（含使用者 sudo）；R-5a 每級約 30 分鐘；正式收集 16 run × 約 10 分鐘（含啟動）＋檢查約 1 天；評估約 2 天。
