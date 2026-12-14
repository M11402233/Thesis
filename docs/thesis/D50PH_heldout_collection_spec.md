# D-50PH 保留 seed 4208–4215：收集規格 v1（2026-12-01，使用者「照建議啟動」確認 §6 三項；寫定於啟動之前）

用途：`E32_rule_baseline_spec.md` v1.1 §6 之正式判定。寫定時開發資料（4200–4207）之 E31／E32 結果已知；4208–4215 尚無任何資料。

## 1. 引用（開發資料之同一管線；md5 於 2026-12-01 在新機器核對與舊機器一致）
| 事項 | 值 | 出處 |
|---|---|---|
| ns-3 | r11 凍結建置（二進位 bed17a3a…、lte df97e0b6…、network 37b7dde7…、mmwave dc7458ca…） | `scripts/r9/d50ph_chain.sh` 閘門 |
| 命令列與環境 | `--RngRun=<s> --simTime=301 --totalUes=50 --e2nrEnabled=true --handoverMode=FixedTtt --configuration=1 --minSpeed=3 --maxSpeed=10 --indicationPeriodicity=1.0 --heuristicType=-1`；`ZT_R7_S2=1`、`ZT_R10_RETX_TAG=1`、不設 `ZT_R10_TRACE` | `scripts/collect_d50ph_r11.sh`、`D50PH_collection_spec.md` §2 |
| 錨點前綴 | r12a（二進位 ce6945ec…）simTime = 4 s，比較 t < 3 s | `scripts/r9/run_r12a_prefix.sh`、`defense_spec_v2_draft.md` §13.5 |
| 開發資料之耗時（量測） | 8 個同時：70.4–73.0 h | `mem_trace.tsv` |
| 記憶體（量測） | 每個峰值 RSS 1.75–1.82 GB；8 個時 MemAvailable 最低 15.8 GB | 同上 |
| 大小（量測） | aux 每 seed 1.59–1.62 GB（8 個約 12.8 GB）；保留之工作目錄 8 個共 76.5 GB；r12a 前綴約 0.9 GB | `du` |
| K4 | 開發 8／8 seed 僅 K4 未通過（已知偏離，使用者 2026-11-27 接受；判準未放寬） | `D50PH_K4_deviation.md` |

## 2. 寫入範圍（全部為新目錄；任一已存在即停）
| 寫入者 | 位置（新機器） |
|---|---|
| `collect_d50ph_r11.sh`（`OUT_DIR` 指定） | `data/ues50_ph_r11_heldout_seeds/`：`_work_*`、`*_aux/`、主檔、`collect_<s>.log`。腳本只在開始與成功結束時清除**自己這次**之 `_work_<tag>` |
| `heldout_chain.sh` | 同上（打包：複製與 gzip，`cp -n`；不刪任何工作目錄）；`data/results/phase2/D50PH_heldout_phase0/` |
| `heldout_r12a.sh`、`check_r12a_prefix_heldout.py` | `data/d50ph_r12a_prefix_heldout/` |

不寫入 `ues50_ph_r11_seeds/`、`d50ph_r12a_prefix/`、`D50PH_phase0/`（開發資料）。不沿用 `d50ph_chain.sh`（其輸出路徑寫死為開發資料之目錄）。

## 3. 流程與驗收（任一失敗即停，不調參數）
1. 啟動前閘門：上表 md5（含收集與檢查腳本）、三個目標目錄不存在、無執行中之模擬、可用磁碟 ≥ 100 GB。`PREFLIGHT=1` 只跑閘門、不寫檔。
2. 8 個收集器同時（親和性同開發收集：預設 CPU）；r12a 9 個短跑（8 seed 開紀錄 ＋ 4208 關紀錄）同時綁於隔離核心。
3. 打包：收集腳本 K 檢查全過者由其自行打包；僅 K4 未通過者由鏈打包（步驟同 `package_d50ph_k4dev.sh`，另核對 gzip 內容與主檔），寫 `K4_DEVIATION.txt`；K4 以外任一失敗 → 該 seed 不打包、鏈停。
4. 逐 seed：N（每窗 50 IMSI、窗 0–299 無缺）、Q-0、Q-4、P-3。**P-6 不適用**（新 seed 無試跑短跑）；以 r12a 之 P-2（短跑與全長於 t < 3 s 逐位相同）作前綴確定性檢查。
5. r12a P-1／P-2／P-3（腳本由原檔複製，僅 seed 範圍改變）。
6. 完成後另行：將 aux、主檔、錨點前綴備份至舊機器並以 sha256 核對（約 14 GB；舊機器可用 25 GB）。**工作目錄保留**；刪除須使用者另行同意。

## 4. 資源與時間
- 磁碟（新機器，可用 123 GB）：收集期間與完成後約用 90 GB，結束時剩約 33 GB（由開發資料量測外推）。
- 時間：約 3 天（開發資料量測 70–73 h；r12a 短跑同時進行）。
- 期間不啟動 E30 佇列（維持暫停）。

## 5. 限制（先寫定）
- 設計凍結範圍僅 **E32／E31 之模型與規則**。E30 規格與 `defense_spec_v2_draft.md` 原保留 4208–4211 作「整個設計凍結後」之最終確認；**一旦在這批資料上看過 E32 結果，之後修改之設計（例如處理調高方向）即不得稱其為未參與設計之資料**，需另收新 seed。
- 收集本身不揭露結果；評估（E32 §6）另行啟動，且需先實作「以指定之 6 個訓練 seed 估計量載入新 seed」（E32 §7）。
- `defense_spec_v2_draft.md` §13.6 原擬以 r12a **全程**錨點紀錄收新 seed；本版改用與開發資料相同之管線（r11 全長 ＋ r12a 前綴），故「3 s 後無錨點失效事件」仍是假設，新 seed 上不作檢查。

## 6. 已確認（2026-12-01，使用者「照建議啟動」）
1. **K4 已知偏離是否適用於 4208–4215**：**適用同一條件**——僅 K4 失敗才打包、逐 seed 標示、判準不改。
2. **這 8 個 seed 之用途** （§5 第一點）：**8 個全部用於 E32 §6**；**2026-12-01 使用者追加：同時供 E33 使用（「可以」）**——E33 之評估方式另於 E33 規格新版寫定，且須在讀取 4208–4215 之前；E32 §6 之判定不受 E33 影響。之後之新設計另收 4216 起。原保留 4208–4211 之用途（E30、防禦規格 v2）由此改為 4216 起。
3. 錨點來源採開發管線（r11 ＋ 前綴），不採 r12a 全程（§5 第三點）：**採用**。

## 7. 執行紀錄
- 2026-12-01 12:35:32（台灣時間）新機器啟動 `heldout_chain.sh`（`K4_RULE=approved`，log `data/results/heldout_chain.log`、`data/results/phase2/D50PH_heldout_phase0/summary.txt`）；閘門通過（可用 123 GB），E30 `PAUSE` 存在。12:38 核對：r11 8 個（seed 4208–4215，命令列同開發資料；環境僅 `ZT_R7_S2=1`、`ZT_R10_RETX_TAG=1`；親和性 0,1,16–27）、r12a 9 個（各綁一核；4208 一開一關），無重複啟動。預計完成 12-04 中午前後（依開發資料 70–73 h 推估）。
