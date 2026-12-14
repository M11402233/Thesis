# OAI 階段 C 可行性測試紀錄（規格 `OAI_C_dataset_spec.md` §3；不寫入正式結果）

機器：舊機器 cindy1（4 核、31 GB RAM、磁碟可用 21 GB）；OAI `~/oai_build_l2a`（openairinterface5g 1d479b2aa9，2025-03-26）；FlexRIC `~/flexric_build_e2apv2_kpmv203_gcc13`。工作目錄 `~/oai_c_feas/`（repo 外）。

## 準備（2026-12-10）
- CN5G：複製 `openairinterface5g/doc/tutorial_resources/oai-cn5g` 至 `~/oai_c_feas/cn5g` 後 `docker compose up -d`（原樹未改）。
- 用戶資料庫：原只有 IMSI 001010000000001–004；以 `~/oai_c_feas/cn5g/add_ues_005_064.sql` 於執行中之 mysql 新增 005–064（複製 004 之列，static IP 改為 10.0.0.6–65），共 64 筆。
- 設定產生：`~/oai_c_feas/bin/mkconf.py`（以 O-1～O-4 之 du0.conf 為範本；每個 DU 改 gNB_DU_ID、名稱、nr_cellid、PCI、F1 本地位址 127.0.0.(4+i)、rfsim port 4043+i；同頻）。

## F-1：CN5G＋RIC＋CU＋N 個 DU，無 UE — **通過**
- N = 4（`f1_n4`）：4/4 F1 Setup accepted、4/4 E2 SETUP RESPONSE；120 s 無 assert／crash。RSS 合計 3.7 GB。
- N = 7（`f1_n7`）：7/7 F1 Setup accepted、7/7 E2 SETUP RESPONSE（RIC 端 7 筆）；120 s 穩定；RSS 合計 6.3 GB、load 1.0–2.2。
- 註：無 UE 時 DU 幾乎不做射頻處理，此項不代表有 UE 時之負載。

## F-2：7 個 DU（rfsim server）＋每 DU 1 個 UE — **通過**（第二次乾淨重跑 `f2_n7k1_b`）
- 第一次（`f2_n7k1`）：7/7 UE 取得 IP（10.0.0.2–8）；attach 後 load 約 20（4 核）。
  - 問題 1：UE 容器改用獨立網路（避免共用 host netns 之 `oaitun_ue1` 名稱衝突）後，ping 100 % 遺失；原因為回覆走容器預設路由（docker0），docker 阻擋不同 bridge 間流量。於 UE 容器加 `192.168.70.128/26 dev oaitun_ue1` 路由後 0 % 遺失。已寫入 `f2.sh`。
  - 問題 2：O-1～O-4 之 xApp（`xapp_kpm_l2a`）寫死最多 4 個 E2 節點（`assert(i < 4)`），7 個 DU 時中止。另編 16 節點版 `~/oai_c_feas/xapp_build/xapp_kpm_c16`（只改節點上限與回呼表；編譯參數同 FlexRIC `xapp_kpm_moni`）。
  - 問題 3：第二次啟動 xApp 時訂閱逾時（RIC 未見新訂閱，疑前一次 xApp 中止後 RIC 狀態殘留）；整套關閉重跑（`f2_n7k1_b`）。
  - 7 UE 同時 ping 之 RTT 約 130 ms（4 核超載之跡象；L2a 單 UE 時遠低於此）。
- 乾淨重跑（`f2_n7k1_b`，120 s）：7/7 UE attach；xApp（16 節點版）Registered／Connected E2 nodes = 7；**每個 DU 120 筆 indication、相鄰 collectStartTime 間隔全為 1 s（119/119）、每筆皆有 `DRB.RlcSduDelayDl`、n_ue = 1**；7 個 UE 同時 ping（0.2 s、1000 B）600/600、0 % 遺失，RTT 平均 127–135 ms（最小 44–56、最大 239–287 ms）；load 約 21（4 核超載）。
- 結論：舊機器可承載 7 DU × 1 UE；高 RTT 顯示已無餘裕，F-3 檢查加 UE 後是否開始掉報告或斷線。

## F-3：7 個 DU × 每 DU 2 個 UE（14 UE）— **功能通過；延遲受主機超載污染**（`f3_n7k2`，120 s）
- 14/14 UE attach；每個 DU 120 筆 indication、間隔全為 1 s、n_ue = 2；14 個 UE 同時 ping 600/600、0 % 遺失。
- RTT 平均 246–264 ms（最大 515–668 ms），為 7 UE 時之約 2 倍；load 21–26（4 核）。
- 判讀：OAI 之 `DRB.RlcSduDelayDl` 與 ping RTT 在此負載下主要反映主機 CPU 競爭，不是無線端行為。**舊機器上收之延遲不宜作為正式資料**；故未再往上加 UE。

## F-4：多 UE 下之 DU 間換手 — **不可得（符合 §1.1 之預期）**（`f4_n2k1`：2 DU × 各 1 UE）
- CU 開 telnet，於 +30 s 對 rrc_ue_id 1 下 `ci trigger_f1_ho 1`。CU log：Handover triggered towards DU 3585／PCI 1 → HO acknowledged → RNTI e329→58fa → 「release request from source DU during HO, marking HO as complete」→ UE Context Release → RRC Release。
- UE 1 之 ping 自觸發時刻起全部中斷（150 s 中 149 筆回覆，全部在觸發前；80.1 % 遺失），**未在目標 DU 恢復**；第二次觸發（+90 s）時 CU 回「ongoing transaction, cannot trigger handover」。
- UE 2（另一個 DU）750/750、0 % 遺失，不受影響。
- 結論：DU 為 rfsim server 之拓樸下，UE 只連到其所屬 DU 之 server，收不到目標 DU，換手必失敗並釋放 UE。多 UE 之 DU 間合法換手在本 OAI 版本＋rfsim 下不可得（不修改 rfsim 之前提下）。

## 小結（2026-12-10）
| 項目 | 結果 |
|---|---|
| F-1 7 DU 起得來 | 通過 |
| F-2 7 DU × 1 UE，每秒報告 | 通過 |
| F-3 7 DU × 2 UE | 功能通過；延遲被 4 核超載灌高（RTT 約 255 ms），舊機器不宜收正式資料 |
| F-4 多 UE 換手 | 不可得 |

# rfsim 通道中樞（hub）測試（2026-12-11；規格 `OAI_C_dataset_spec.md` §7；舊機器；不寫入正式結果）

hub 原始碼 `~/oai_c_feas/hub/rfsim_hub.c`（單執行緒、輪詢非阻塞 socket；DU 與 UE 都以 client 連 hub；每條 DU–UE 鏈路一個增益、無雜訊、無衰落；不改 OAI 原樹）。啟動腳本 `~/oai_c_feas/bin/r.sh`、`r_ho.sh`。md5（R-0／R-3 當時）：`rfsim_hub.c` 5c99c043…935ce4、`r.sh` a33d42bc…、`r_ho.sh` c5e83bc2…（完整值見 `~/oai_c_feas/hub/md5_r0r3.txt`）。

## R-0：hub ＋ 1 DU ＋ 1 UE（`r0_n1k1`）— 通過
- UE 取得 IP（首次即附著）；ping 300/300、0 % 遺失、RTT 22–65 ms（平均 35 ms）；KPM 60 s 內 60 筆、每秒一筆；負載約 1.5–3.2。

## R-3：hub ＋ 2 DU × 各 1 UE，對 UE 1 換手兩次（去、回）（`r1_n2k1`）— 通過
- 兩個 UE 皆附著。CU log：兩次 `Handover triggered … acknowledged … RNTI 更新 … handover for UE 1 complete!`（目標 PCI 1，再回 PCI 0）。
- UE 1：750 筆中 749 筆回覆（0.13 % 遺失）；**每次換手有約 5.5 秒之服務中斷**（中斷期間之封包被排隊，回覆之 RTT 自 5.5 s 遞減至正常），中斷後恢復。UE 2（另一 DU）：750/750、無任何空窗。
- 觀察（不歸因）：中斷結束時間與腳本於觸發後 3 s 將 hub 增益對調（目標 0 dB、來源 −10 dB）之時刻相近；是否因增益對調而縮短中斷，本次無法分開。若 R-5 要用換手之中斷時間，須另行量測。
- 通道為人工增益（UE 對非服務 DU −10 dB）；換手由 CU 指令觸發，非 A3 事件。

## R-4：hub ＋ 7 DU × 各 2 UE ＋ 對 UE 1 換手（`r4_n7k2`；舊機器）— **未通過（結果不可判讀）**
- hub 穩定運行 ~20 分鐘、7 DU 全數連上並送出 E2 SETUP；負載 6–11。14 個 UE 中 12 個最終取得 IP（ue3-2、ue5-2 在 90 s 視窗內與結束時皆未附著／無 IP 紀錄為 0 者），各 UE 附著耗時 20–130 s。
- ping：14 個 UE 中 9 個 750/750（或 746/750），5 個 0 回覆（u1、u4、u6、u11、u13）。這 5 個正是「附著等待視窗（90 s）內未完成」者；`r.sh` 只在視窗內附著成功時才加 UE 內之路由（`ip route add 192.168.70.128/26 dev oaitun_ue1`），故遲附著者無路由、ping 不通。**這是測試腳本之缺陷，不是 hub 之結果。** u2 僅 150 筆回覆（原因未查）。
- 換手：CU 對 rrc_ue_id 1 觸發 → 目標為 DU 3586／PCI 2（不是我預設之 DU 1）；hub 中 UE 1 對 DU 2 之增益為關閉，UE 聽不到目標，換手未完成（第二次觸發回 "handover for UE 1 ongoing, cannot trigger new"）。**這是測試設定之缺陷（未對 CU 選擇之目標 DU 開增益），不是 hub 之結果。**
- 判讀：R-4 不能證明或否證 hub 在 7 DU × 14 UE 下之換手。依 §7.4「失敗即停並回報、不調參數硬讓它通過」，**不在舊機器重跑**。新機器 R-5 前須先修：(1) 附著等待改為逐 UE 檢查 IP、遲附著者補路由；(2) 對換手之 UE，對所有候選 DU 都開 −10 dB 增益（或先查 CU 之目標選擇規則）；(3) 舊機器 4 核對 14 UE 過載，附著時間 20–130 s，延遲不宜解讀。
