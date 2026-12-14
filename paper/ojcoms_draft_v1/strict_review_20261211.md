# 嚴格審稿預檢：OJCOMS 初稿 v1（2026-12-11）

- 對象：`paper/ojcoms_draft_v1/main.tex`（12-11 修正後版本）。行號指 main.tex。
- 標準：以 OJCOMS 期刊審稿人的嚴格標準看；不計時間與投入，處理方法可以包括重跑實驗，或重新設計核心問題與貢獻。
- 交叉閱讀的原文：
  - 本機 PDF：Rogue Cell、Hung 2024/2025、Hashem Eiza、Liu 2007、Moudoud & Cherkaoui（`~/Downloads/Enhancing.pdf`，稿中未引）。
  - 線上原文：Alimohammadi 2026（arXiv 2512.01596 v2）、Eghtesad 2026（2603.11433）、Xiao & Weng（2602.10162）、Yu 2025（2509.03000）、INVARAN（USENIX Sec '26 全文 PDF）。
  - 另做文獻搜尋，結果見 §4。
- 標記方式：
  - 每項先寫【審稿人會怎麼說】，再寫【稿中依據】，最後寫【處理】。
  - 處理分四級：T＝改寫即可；A＝用既有輸出重新分析；E＝新實驗或重跑；R＝重新設計問題或貢獻。

---

## 0. 結論先講

最可能讓稿件被拒的是下列五點（M1–M5）。前三點都打在「貢獻是什麼」：

1. **M1 主要設計被自己的簡單基線支配。**
   - 定位上，last-record 規則只排除 0.11%，EAL 排除 25.9%。
   - 學習上，LP 沒有勝過 UR，held-out 達標 0/8。
   - 偵測上，雙向監督式 LSTM 在 ×0.6 比 peer check 高 +0.555。
   - 審稿人會問：作者提出的哪一個元件是值得採用的？
2. **M2 主要的統計檢查看不到真正會引誘流量的攻擊方向。**
   - 向下操縱的 lift 為負，SR 對引誘率幾乎沒有作用。
   - 弱攻擊時，即使精確排除被竄改的回報，regret 反而上升。
3. **M3 新穎性主要是把既有元件組合起來。**
   - 守恆律、中位數/MAD 鄰居比對、PSRO、shield 都已有前例。
   - INVARAN 對其所發現漏洞的修補建議就是「驗證 cell ownership」，與本稿的成員檢查同一類。
   - Rogue Cell 已量過引誘對 traffic steering 的影響，而且是在 live RIC 上。
4. **M4 信任根與部署假設可能不成立。**
   - NPN 多為 5G SA，沒有 LTE 錨點。
   - EN-DC 的 MeNB 本來就知道每個 UE 的 SgNB，有了它，定位問題幾乎不存在。
   - 三項受信任輸入都直接讀模擬器，沒有走 E2。
5. **M5 評估方法的效度。**
   - 結果來自單一情境的開迴路代理決策。
   - 學習型攻擊者看到 peer median，超出威脅模型。
   - 主評估的倍率範圍人為設限；放寬後 SR 的引誘率是 82%。
   - held-out seed 被多項分析重複使用，其中兩項是事後設計。
   - 引誘率有三種分母。

如果只改文字，最好的結果大概是 major revision。要穩定過審，至少需要 §3 重新定位方案中的一種，並配合 M1、M2、M4 的實驗處理。

---

## 1. 主要問題（major）

### M1　提出的設計被簡單基線支配
【審稿人會怎麼說】
- 作者提出 EAL，卻自己證明一條 last-record 規則在相同受信任紀錄下排除的其他節點正常回報少兩百多倍（L300、Table V）。
- 作者提出 LP，卻在預設成本限制下沒有優於 UR，held-out 達標 0/8（L348）。
- 作者主張 peer reference，同誤報條件下卻不如雙向 LSTM（Table IV）。
- 依 Arp 等人的標準，這篇論文的「方法」沒有勝出的元件。

【稿中依據】
- L54 自己寫出「EAL's hold design brings no benefit」。
- L56 寫「no additional advantage of the learned policy」。

【處理】
- **T**：不要再把 EAL 稱為主要設計，改以 last-record＋wait 為主要設計，EAL 降為消融。理由可以寫成：只有在事件延遲超過一窗時，hold 才有價值。
- **E**：量測事件到達延遲，才能判定 EAL 與 last-record 哪個合理。可在 OAI CU/DU 分離架構上量 F1 handover 事件經 E2 送達 RIC 的時間分佈；12-11 已有 OAI hub，R-5 排在 E30 v2 之後。
  - 若延遲 > 1 窗的比例不可忽略，EAL 才有存在理由。
  - 若可忽略，EAL 就應移除。
- **R**：LP 的定位已改成「評估工具＋一種更新方式」。但若 LP 仍放在方法節，審稿人仍會把它當成提出的方法。可考慮把 LP 移到「被評估的防禦之一」，論文主體改為評估方法本身（見 §3 方案 A）。
- **A／E**：不要用二元的「是否達標」比較 LP 與 UR，改比較 **Pareto 前緣**。
  - 做法：掃描乾淨成本權重或門檻，畫出「exploiter 引誘率 vs 乾淨誤拒／非 trusted 率」兩條曲線，在相同乾淨成本下比較。
  - 目前「0/8 vs 4/8」只說明 LP 停在較貴的工作點，不能說明 LP 較差。這是審稿人最容易指出的比較瑕疵（參見 memory：近似相等的 FPR 不等於相等）。

### M2　檢查看不到會引誘流量的方向；排除反而使決策變差
【審稿人會怎麼說】
- Traffic steering 被引誘到的是「回報較低延遲」的 cell。作者的主要統計檢查對向下操縱的 lift 為負（L250）。
- SR 在被引誘的窗中只標出 2.3–2.9%（L335）。
- 弱攻擊時，精確排除被竄改的回報仍使 regret 上升，8/8 seed 都是如此（L337）。
- 這等於說明「驗證後排除」這個架構本身有問題，不只是門檻沒調好。

【處理】
- **R（建議）**：把 admission 從「排除」改成「以受信任估計值替代」，做法類似 robust/decision-aware estimation。
  - 例如 low-trust cell 的延遲改用 peer median 的上界，或該 cell 最後一筆 trusted 值，而不是把 cell 移出候選。
  - 這直接處理弱攻擊排除悖論，而且能寫成一個正面的方法貢獻：decision-aware admission。
  - 需重跑決策重放，並且用同一組分母。
- **R**：建立向下方向的「物理下界」參照，取代單純的 peer 偏差。
  - 低延遲必須與負載一致：PRB 占用、排隊 UE 數、HARQ 往返時間的下界。
  - 這正是 Liu 2009／Xiao & Weng 所說「量測模型」型的檢查。Xiao & Weng 的結論也是要有殘差以外的互補檢查。
  - D-50PH 已有原生 PRB（e2nr），可以做。
  - 注意：P_i（吞吐量—資源）已在 2026-10-13 由你決定移除。此路線是延遲—負載下界，不是 P_i，但仍屬於「重新引入資源參照」，需要你決定。
- **T**：如果不改設計，就要把 M2 寫成論文的核心發現，放進摘要第一句和標題，而不是放在結果中段。

### M3　新穎性
【審稿人會怎麼說】
- L89 自己寫「We take these concepts as given」，貢獻只剩組合。
- 對照文獻：
  - 守恆律：WATCHERS。
  - 中位數/MAD 鄰居：Liu 2007。
  - 跨 cell 比對：Asghar 2017、Rogue Cell 的 cross-cell embedding。
  - PSRO＋DRL 做 FDI 偵測：Eghtesad 2026，已含誤報成本與決策影響（總旅行時間）。
  - Shield：Alshiekh。
- 已核對的原文指出三件事：
  - **INVARAN**（全文已讀）明寫：xApp 缺 cell-ownership 驗證，惡意 RAN 可以「falsely claims to control both cells and submits a manipulated measurement report」；修補建議是「the xApp must validate cell ownership」。這與成員守恆屬同一類「結構一致性」檢查。
  - **Rogue Cell** 在 OSC RIC＋模擬器上量到攻擊者多拿 248.5% 的 UE 分配。「把驗證連到 steering 決策」不是首創，而且他們是閉迴路。
  - **Alimohammadi 2026** 的威脅模型已包含「compromised E2 nodes, where adversaries directly control the data source」。「認證不代表數值為真」這個動機不是本稿首先提出。

【處理】
- **T**：Related Work 要正面說明差異。
  - 與 INVARAN 的差異：他們是離線測試找邏輯漏洞，本稿是執行期資料驗證，並量測驗證的盲點。
  - 與 Rogue Cell 的差異：他們的威脅是多營運商 cell operator；本稿是 NPN 單一營運商內的節點。他們用學習的 embedding，本稿用顯式約束。
  - 與 Eghtesad 的差異：他們宣稱均衡最優；本稿不宣稱均衡，而是量測殘餘攻擊面。
- **R**：新穎性要來自「問題與發現」，而不是元件。見 §3 的三個重新定位方案。

### M4　信任根與部署假設
【審稿人會怎麼說】
1. **NPN 大多是 5G SA**，例如工廠與園區的 SNPN。方法卻需要 LTE 錨點（cell 1）。在 SA 架構下，信任根是什麼？
2. **EN-DC 下 MeNB 執行 SgNB Addition/Change**，本來就知道每個 UE 由哪個 gNB 服務。既然錨點已受信任，它的每 UE 服務節點對照表可以直接定位，那 GV/EL/EAL 三種設計在解決什麼問題？
   - 這也解釋了 last-record 為何勝出：它就是在重建這張表。
3. **受信任輸入**（錨點 UE 名單、換手事件、初始附著）都從模擬器直接讀取，「current E2 does not deliver them」（L104）。核心檢查建立在沒有交付路徑的輸入上。
4. **為何信任錨點卻不信任 gNB？** 攻擊者能攻陷一個 E2 節點，為何不能攻陷錨點或 CU？

【處理】
- **R（建議）**：把信任根改為 **O-CU-CP**，攻擊點限於 O-DU（或 O-CU-UP）的 KPM 組裝，在 SA 架構下重新推導。
  - CU-CP 持有 RRC 上下文與 F1 UE context，天然知道每個 UE 在哪個 DU。
  - 受信任輸入可對應到標準介面：E2SM-RC 的 UE 識別／RRC 狀態報告、E2SM-KPM 由 CU-CP 回報的 RRC 連線數、F1AP 的 UE context 事件。
  - 威脅模型也更合理：DU 位於現場、實體可接觸，CU-CP 可以放在受保護的邊緣機房。
- **E**：在 OAI（CU＋2 DU＋F1 HO，L2a 已做過）上實際以 E2 交付這些輸入，量測到達延遲與遺失率。這同時回答 M1 的事件延遲前提。
- **T**：至少要在 System Model 正面回答第 2 點，並說明 last-record 規則就是這張服務節點表的近似。

### M5　評估效度
**5a 開迴路代理決策（L209）**
- 【審稿人會怎麼說】引誘流量會增加該 cell 的負載與延遲，攻擊可能自我修正，也可能自我放大，開迴路量不到這些。代理決策是「選回報延遲最低者」，而 ns-O-RAN 的 TS xApp（Lacava 2024）用的是吞吐量預測。
- 【處理】**E**：在 ns-O-RAN 閉迴路中，接上 Lacava 的 TS xApp（或其簡化版），在線上注入攻擊，量測 UE 實際吞吐量與延遲。至少做一組閉迴路結果，佐證開迴路結論的方向。

**5b 攻擊者資訊超出威脅模型（L193、L415）**
- 【處理】**E**：E30 v2（只看自身歷史）正在跑，完成後取代主結果；這已排定。
- 另外要補一個**白箱攻擊者**：知道規則與門檻，符合 Kerckhoffs 原則。審稿人會認為只看自身歷史的攻擊者太弱，安全評估應假設演算法公開。

**5c 主評估倍率範圍人為設限**
- 【審稿人會怎麼說】範圍放寬後 SR 的引誘率是 82%（L387），防禦卻沒有針對寬範圍重訓。主結果（20.5→12.4%）所在的範圍並非最壞情況。
- 【處理】**E**：以寬範圍作為主評估，防禦也在寬範圍下重新做交替訓練；[0.5,1.5] 改為敏感度分析。

**5d PPO exploiter 不代表最佳反應**
- 【審稿人會怎麼說】只有 3 個 exploiter、6×10⁵ 步，沒有可利用度曲線，「學到的攻擊者比腳本強」只是下界。
- 【處理】**E（建議，很划算）**：
  - 防禦端是確定性的，重放環境也是確定性的；攻擊者動作只有 1 維，且受速率限制。因此可以用搜尋或規劃（DP／MPC／CMA-ES，並給予 oracle 存取）求每個 seed 的近似最佳開迴路攻擊序列，作為**攻擊力上界參考**。
  - 報告 PPO 與 oracle 攻擊之間的差距。這比再加 exploiter 更能回應 Tramèr／Carlini 的 adaptive-attack 標準。

**5e 資料切分與事後分析**
- 【審稿人會怎麼說】稿中自承 held-out 被重複使用、兩項分析是事後設計（L51），融合順序、EL/EAL、決策比較也都是看過結果後才定的。這是 garden of forking paths。
- 【處理】**E**：4216–4223 已排定收集。把**所有標題數字**的分析計畫（指標、分母、檢定、判準）一次寫定並加上時間戳，在新 seed 上只讀一次。以 seed 為單位做 bootstrap 信賴區間，並做多重比較校正。

**5f 三種引誘率分母（L311）**
- 【審稿人會怎麼說】同一個攻擊，SR 的引誘率在不同表裡是 50.1% 和 41.9%，讀者無從比較。
- 另一個問題：opportunity window 是「所有防禦與 exploiter 的交集」，分母依賴於被比較的防禦集合，增減一個防禦就會改變其他防禦的數字。
- 【處理】**A**：全文統一用一個主要分母，例如「所有窗，沒有決策的窗另計為不可用」，同時並列可用率與 regret；交集分母移到附錄。

**5g 單一情境**
- 【審稿人會怎麼說】只有 configuration 1、7 gNB、50 UE、單一移動模型。12 UE 只是縮小規模，不是另一種情境。
- 【處理】**E**：至少加一個不同拓撲或密度的情境，例如較少 cell 的工廠型 NPN，或不同 ISD／頻段。

---

## 2. 次要但一定會被問到的問題（minor-to-major）

| # | 審稿人會問 | 稿中位置 | 處理 |
|---|---|---|---|
| m1 | 部署值 τ_S=4 的乾淨每窗誤報是 7.9%（L241），本身就超出 Table IV 的 [0.5%,2%] 排名範圍，而作者把它排除在比較之外。 | L241, L270 | **A**：給 ROC/AUC 與 τ_S 掃描，說明 τ_S=4 的工作點與它的乾淨成本（low-trust 比例）。也可以 **E**：改用校準到目標 FPR 的門檻重跑。 |
| m2 | 「16,800/16,800 插入全被偵測」是集合比較的必然結果，不是實證發現。 | L217, Table II | **T**：降級為「檢查實作正確性」。真正的實證結果是乾淨 0/2,400 加上盲點（重列真實 UE 91% 被准入），應以盲點為主。 |
| m3 | 重列真實 UE 的盲點有沒有解法？ | L217 | **R/E**：用 M4 的服務節點對照表即可關閉，因為該 UE 目前的服務節點不是攻擊者。這可以變成正面結果。 |
| m4 | Lift 不是偵測率；label 已經定義到 (node, window)，為何不報 TPR/FPR？ | L209 | **A**：補每筆回報的 TPR@固定 FPR 與 ROC。 |
| m5 | 雙向 LSTM 的輸入本來就含 peer residual，所以 Table IV 其實證明「peer 參照＋學習」較佳，並不反對 peer 參照。 | L252 | **T**：改寫成支持 peer 參照的證據。**E**：讓 LSTM 面對學習型攻擊者，看它被規避的程度。目前只有固定攻擊。 |
| m6 | 「不需攻擊樣本、不需方向先驗」不構成優勢：方向只有上、下兩種，可以窮舉。 | L252 | **T**：改主張為「對未見過的攻擊型態（漂移、學習型）的泛化」，並用 **E** 驗證：在 step 上訓練，在 drift 與學習型攻擊上測試。 |
| m7 | 延遲量不是 3GPP 的 RLC SDU delay（L121），而業界 TS xApp 用的是吞吐量、PRB、RSRP。Alimohammadi 的 6 個 KPM 全是吞吐量、PRB、UE 數類。稿中只驗證延遲與 UE 名單。 | L121, L411 | **R**：至少涵蓋一個標準 KPM，例如 DRB.UEThpDl 或 RRU.PrbUsedDl，並建立對應的物理一致性。**T**：最少也要在 Scope 中說明，這次只驗證 KPM 的一部分。 |
| m8 | 模擬器打了三個自訂修補，K4 驗收失敗而且「full extent unknown」（L203）。 | L203 | **A**：量化 K4 偏差影響了多少窗，並做排除這些窗的敏感度分析。**T**：修補要開源並附對照測試。 |
| m9 | 「Zero trust」只是包裝：NIST 800-207 談的是逐次存取決策，本稿做的是資料驗證。另外 ZTRAN、Moudoud、Ramezanpour 已有 O-RAN ZT＋ML。 | 標題、L47 | **T**：寫出 PDP/PEP 的對應關係，或把標題改成 telemetry/KPM verification。並補引 ZTRAN 與 Moudoud（§4）。 |
| m10 | peer check 需要至少 2 個 peer；典型工廠 NPN 只有 2–4 個 cell，OAI 的 2 cell 實測全部是 abstain（L401）。 | L401, L413 | **E**：做 cell 數與 UE 密度的抽樣實驗（從 7 cell 抽 3、4、5），報告證據可得率與 abstain 比例。 |
| m11 | 串謀（m 個節點移動中位數）在 50 UE 資料上沒有做。 | L413 | **E**：做 m-sweep，加上串謀的學習型攻擊者。 |
| m12 | 安全性質 S1/S2 在資料中從未被觸發，只檢查了程式結構（L399）；S3 允許 LP 比 SR 寬鬆，「rule floor」的說法因此有誤導之嫌。 | L399 | **T**：改稱「LP 不寬於最寬門檻下的規則」，不要叫 floor。**E**：注入硬否決與缺證據的情境，讓 S1/S2 真正被執行到。 |
| m13 | 計算時間只量離線重放，不含 E2SM 解碼與傳輸；硬體是舊 Xeon。 | L401 | **E**：在 OAI＋FlexRIC 上量端到端時間，trusted 路徑也要被走到，所以需要 ≥3 cell。 |
| m14 | 摘要幾乎全是負面或混合結果，讀不出主要貢獻。 | L32 | **T**：依 §3 選定的定位重寫，第一句寫主要發現。 |
| m15 | 沒有程式與資料可得性聲明。 | — | **T**：OJCOMS 鼓勵附上，模擬器修補、注入程式、seed 清單都應公開。 |
| m16 | 6 輪 PSRO、3 個 init 是否收斂？沒有可利用度或 NashConv 曲線。 | L197 | **A**：補每輪 exploiter 引誘率曲線。不宣稱均衡沒問題，但要說明輪數是怎麼決定的。 |
| m17 | 融合順序是在評估之後改的（L167），而且「four checks」語焉不詳。 | L167 | **T**：寫清楚四項檢查是什麼，或移到附錄。 |

---

## 3. 重新定位方案（不計成本）

三個方案都避開「元件新穎性」，改從問題與發現取得新意。

### 方案 A（建議）：KPM 驗證對抗自適應竄改節點時的殘餘攻擊面
- **核心問題**：當獲授權的節點會針對已部署的驗證調整竄改方式時，各種驗證設計還能保護多少「決策」？代價是多少正常回報？
- **貢獻**：
  1. 一套以決策為中心的評估協定：統一分母、引誘率／regret／連帶損失並列、白箱與 oracle 上界攻擊者、預先登記的 held-out。
  2. 用這套協定評估多種防禦：規則、peer、監督式 LSTM（Alimohammadi 型）、cross-cell AE（Rogue Cell 型）、UR、LP。
  3. 三個一般性發現：
     - 偵測不等於決策保護（向下盲點、排除悖論）。
     - 一般會說「沒找到攻擊不等於安全」；我們把差距量化，也就是 PPO 與 oracle 攻擊之間的差。
     - 更新防禦的收益主要來自攻擊者退讓。
- **契合度**：符合「DRL 為核心」的決定（memory 11-18），也符合 12-08 建議的軸 A。
- **需要的工作**：
  - 補 Alimohammadi 型與 Rogue Cell 型基線，並讓它們面對學習型攻擊者。
  - oracle 攻擊者。
  - 寬範圍設為主評估並重訓防禦。
  - 新 seed 預先登記。
  - 至少一組閉迴路結果。

### 方案 B：以決策為中心的准入（decision-aware admission）
- **核心問題**：驗證結果應該怎麼進入控制決策，才能在弱攻擊下不比不驗證更差？
- **貢獻**：
  - 以「替代」取代「排除」的准入方式。
  - 延遲—負載的物理下界，用來關閉向下盲點。
  - 證明或實證在所有攻擊強度下 regret 不高於不檢查。
- **評估**：這是正面的方法貢獻，最能回應 M1、M2。但需要新設計，而且 DRL 的角色會變小。

### 方案 C：分離式 RAN 中 KPM 的信任根與可歸責性
- **核心問題**：給定哪些受信任輸入（CU-CP 的 UE context、F1／E2 事件），哪些竄改可以被偵測、哪些可以被定位？
- **貢獻**：
  - 可偵測性與可識別性的形式分析，參照 Pasqualetti 在 CPS 的 detection vs identification。
  - 在 OAI 上實作交付路徑並量測延遲。
- **評估**：最能回應 M4，但等於放棄 DRL 主體，與 11-18 的決定衝突。

**建議**：以 A 為主軸，加入 B 的「替代式准入」作為唯一提出的方法元件，C 的 CU-CP 信任根則用來修正系統模型。
- 這樣 M1 有正面元件可以回答，M2 被轉成發現加修補，M4 有合理的信任根。
- 代價是 E30 v2 之後還要再加一輪實驗。這與 12-10「收斂、不加救援實驗」的原則衝突，需要你與老師決定。

---

## 4. 交叉閱讀：已核對事項與缺漏文獻

### 4.1 稿中引用的核對結果
| 引用 | 稿中說法 | 原文核對 | 需要改嗎 |
|---|---|---|---|
| Alimohammadi 2026（B2） | 放大 1.2–1.5、ADR ≥97.9% | V-B 原文：「amplifying the mean and covariance of targeted UEs' KPM distributions … AF of 1.2, 1.3, 1.4, and 1.5」；「≥97.9%」是**四種架構**（LSTM/GRU/1D-CNN/Transformer）合計的說法，FPR ≤0.07%；LSTM 單獨為 97.99–99.40%。 | 數字正確。說法可以更精確：「across four architectures」。B2 大致可以結案。 |
| 同上 | 「notes that slow, stealthy poisoning may be missed」 | 來自 VI-B，但只讀到摘要層級，沒有逐字核對。 | 投稿前請逐字核對 VI-B 原句。 |
| 同上 | 「need labelled attacks」 | 原文是用注入異常後的資料，取 80% 訓練，但沒有明說需要標籤。 | 建議軟化為「are trained on data containing injected attacks」。 |
| 同上（補充） | — | 威脅模型含 MitM 與 compromised E2 nodes；KPM 是吞吐量、PRB、UE 數；**沒有量測下游決策影響**；沒有 zero trust 或信任狀態；不使用跨 cell 參照。 | 這些都是可以寫進 Related Work 的差異點（對應 m7、M3）。 |
| INVARAN | 「xApp did not verify cell ownership, letting a malicious RAN node fabricate measurements」 | 全文確認：「Due to the lack of cell-ownership validation (Issue #1), the xApp accepts this falsified report」。 | 正確。但他們的修補建議（validate cell ownership）與本稿接近，要寫清楚差異（M3）。 |
| Yu 2025 | 只證明設定沒被改，不證明數值為真 | 確認：o-ran-kpm 只雜湊 measurement objects、reporting interval、subscription path。其動機段寫已認證的 O-RU 可以「falsify telemetry (e.g., KPMs)」。 | 正確。動機段那句可以引到 Introduction，支持問題的存在。 |
| Rogue Cell | per-cell LSTM AE 加上其他 cell 的 embedding | 確認：「concatenated with the aggregated latent space」。另外有 6 gNB、50 UE、OSC RIC、APATE 使 UE 分配多 248.5%；威脅者是 multi-operator 中的 cell operator。 | 稿中說法正確。需補兩點：他們有決策影響，而且是閉迴路（M3、M5a）。 |
| Eghtesad 2026 | PSRO＋DRL、誤報成本 | 確認：目標式含 C_f·\|F\|；以 PSRO 求 MSNE；評估只做與固定啟發式攻擊的 cross-play，沒有 exploitability，也沒有多 seed 變異。決策影響用總旅行時間。 | 正確。可以把「本稿有 held-out 與 exploiter 評估、不宣稱均衡」寫成差異。他們宣稱「worst-case bound」，本稿正好提供反例式的視角。 |
| Xiao & Weng | 一致的注入可規避殘差檢測 | 確認，並主張需要「complementary defenses beyond measurement consistency tests」。 | 可引來支持 M2 的物理下界方向。注意：他們的定義其實比「不可偵測」弱。 |

### 4.2 稿中沒有、但審稿人可能提出的文獻（書目要在引用前再核對）
- **ZTRAN**：Abdalla, Moore, Adhikari, Marojevic，arXiv 2403.04113，IEEE Wireless Commun. Mag.。這是 O-RAN 的 zero-trust xApps，Alimohammadi 也引用了。稿件標題有 zero trust，不引的話會被指出。
- **Moudoud & Cherkaoui**，「Enhancing Open RAN Security with Zero Trust and Machine Learning」（本機 `~/Downloads/Enhancing.pdf`）：Q-learning 信任分數加上 ZT 架構，用 UNSW 資料集。屬於 ZT＋RL 的 O-RAN 前例，要說明它是存取控制，與本稿的資料驗證不同。
- **KPI Poisoning 預印本**：arXiv 2505.05537，對應 FNWF 2024。確認書目一致即可。
- **xApp 對抗式 ML**：
  - arXiv 2201.06093（O-RAN AML threat analysis）
  - 2406.12299（Exploiting and securing ML in Near-RT RIC）
  - 2510.18160（black-box evasion on O-RAN apps）
  - IEEE 11146522（dynamic defense for xApps）
  - 2607.06647（ORAN-DEFEND）
  - 這些可以支持「學過的偵測器會被規避」，用來佐證 m5、m6。
- **O-RAN 資料面調查**：arXiv 2611.34262（From Telemetry to Intelligence）、MDPI Future Internet 18(1):29（cyber-range，把 E2SM-KPM parameter tampering 列為威脅）。用來證明問題已被社群承認。
- **方法論文獻**（`references_survey_20261203.md` 已列出但稿中沒有引用）：
  - Pasqualetti、Fawzi：偵測不等於識別，直接支撐定位那一節。
  - Tramèr 2020、Carlini 2019：自適應攻擊評估。
  - Gleave：對抗策略。
  - Henderson、Agarwal：RL 評估的統計方法。
  - Elmachtoub、Donti：以決策損失評估。
  - Pierazzi：問題空間中的攻擊者約束。
  - 這幾篇補上後，可以把 M5 的多數方法質疑轉成「我們依循 X 的建議」。

---

## 5. 依投入排序的處理順序
1. **只改文字，投稿前就能做**：
   - 主要設計改為 last-record＋wait（M1）。
   - 回答 EN-DC MeNB 本來就知道 SgNB 的問題（M4-2）。
   - 統一分母（5f）。
   - m2、m5、m9、m12、m14、m17。
   - 補 ZTRAN、Moudoud 與方法論文獻。
   - 精修 Alimohammadi 的說法。
2. **用既有輸出重新分析**：Pareto 比較（M1）、ROC 與 TPR（m1、m4）、K4 影響量化（m8）、PSRO 每輪曲線（m16）。
3. **新實驗，已在排程內**：E30 v2 取代 peer-median 攻擊者（5b）、4216–4223 預先登記（5e）、OAI R-5 量事件延遲（M1、M4）。
4. **新實驗，需要你決定**：
   - oracle／白箱攻擊者（5b、5d）。
   - 寬範圍主評估並重訓（5c）。
   - 閉迴路 TS xApp（5a）。
   - 補 LSTM／AE 基線對抗學習型攻擊者（m5）。
   - 縮減 cell 數的抽樣（m10）。
   - 串謀（m11）。
5. **重新設計，需要你與老師決定**：§3 的方案 A＋B（替代式准入、延遲—負載下界）、CU-CP 信任根。
