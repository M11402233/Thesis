# 文獻總表與定位差異（2026-12-08 彙整）

彙整來源：`thesis_v13.md`（差異表、參考文獻）、`DRL_related_work_scan_20261107.md`、`references_survey_20261203.md`、`related_work_gap_20261208.md`。本檔未新增閱讀；之後文獻以本檔為準更新。

**讀取深度**：【全】讀過全文｜【部】HTML 前段或相關段落｜【摘】只看摘要或搜尋摘錄｜【目】只核對書目｜【？】紀錄中沒寫。引用任何數字前仍須對原文。

## 0. 先看這裡：現在能說與不能說

**可主張（限「所讀文獻中未見」，且定位軸尚未定案）**
1. 對合法身分之內部節點，以現場跨來源一致性驗證，並用針對該防禦訓練之攻擊者評估。
2. 學習型與簡單規則防禦在相同乾淨代價上限下之比較（本研究結果：學習端沒有額外好處；新 seed 確認執行中）。
3. 防禦效果以控制決策（誘導率、延遲損失、可用性）衡量。

**不可主張**
- 守恆檢查、鄰居共識、移動合理性任一項為新（1998–2018 已有先例）。
- DRL 攻擊者、PSRO、攻防互訓、含誤報成本之 RL 偵測。
- O-RAN 上之攻防賽局（Wu 2026）。
- KPI／回報偽造攻擊本身、「應驗證回報來源」、跨來源交叉驗證之構想。
- 學習式偵測器可被規避或植入後門；O-RAN 零信任＋RL；OAuth 引入 O-RAN。
- 「固定誤報率下簡單基線可勝過複雜監測」單獨作為新意（Wu §7 有一例）。
- 「首次」「沒有人做過」。

## 1. 最接近的工作（審稿人最可能拿來比的）

| 文獻 | 深度 | 他們做什麼 | 與本研究的差異 | 要注意 |
|---|---|---|---|---|
| Alimohammadi 等，KPI Poisoning（FNWF 2024） | 【摘】 | 被攻陷節點放大 KPI；LSTM 看自身歷史 | 無跨節點參照、守恆、准入 | 本研究基線 B-LSTM |
| Alimohammadi 等，多層防禦（OJCOMS 2026） | 【部】 | 執行期三層防禦；固定 AF 1.2–1.5 | 單一串流；攻擊者不適應；只報偵測指標；原文稱唯一基線為無防護 | 數值依預印本，正式版待核 |
| Aizikovich 等，Rogue Cell（arXiv 2505.01816） | 【部】 | 惡意 cell 改自家 KPI；LSTM 自編碼器＋他 cell 嵌入 | 他 cell 是學出的嵌入、非明確約束；無簡單規則基線；防禦不看決策後果 | 基線 B-AE 未實作 |
| Wu、Farooq、Li（GameSec 2026） | 【全】 | 操弄「決策 → 遙測分佈」；Stackelberg；線性化三切片 | 他們的遙測是真的、環境被操弄；本研究是偽造上報值；他們無跨節點證據、無 DRL | 已做 O-RAN 賽局、5 % 誤報下比監測器、SLA 下限 |
| Eghtesad 等（arXiv 2603.11433，交通） | 【全】 | PSRO＋DRL 攻防；reward 含誤報懲罰 | 偵測只看被擾動資料；無規則下限 | **結果相反**：學習防禦勝似然門檻基線 4／34／14 %，但未對齊誤報代價；差異能否解釋方向未驗證 |
| Chen 等（arXiv 2411.12130，電網） | 【全】 | 對抗式多代理 RL 偵測假資料 | 無獨立誤報成本、無 FPR 與延遲 | 純對抗訓練會過度特化 |
| Yang 等，InvaRAN（USENIX Security 2026） | 【部】 | 測試工具；找出 xApp 未驗 cell 歸屬 | 離線測試、非執行期；歸屬檢查擋不住對自身 cell 之偽造 | 可作威脅實例 |

## 2. 三類證據的概念先例（必引，不可當新意）

| 本研究 | 先例 | 深度 | 差異 |
|---|---|---|---|
| C_i 母體守恆 | Bradley 等 WATCHERS（1998） | 【目】 | 守恆對象是封包流；本研究是登記之 UE 母體 |
| C_i 盲點 | Hughes、Aura、Bishop（2000） | 【摘】 | 守恆可被滿足守恆之攻擊繞過，與 k 換 k 同性質 |
| S_i 同窗共識 | Liu、Cheng、Chen（INFOCOM 2007） | 【全】 | 離群約 20σ、攻擊固定；本研究處理界內偽造 |
| S_i（良性故障） | Asghar 等（2017） | 【目】 | 無對手；「跨 cell 勝自身歷史」方向已有 |
| H_i 移動合理性 | Leinmüller 等（2006）、VeReMi（2018） | 【目】／【摘】 | 對象是車輛自報位置 |
| 界內偽造使殘差偵測失效 | Xiao & Weng（2026，電網） | 【摘】 | 寫限制時引 |
| 他領域跨 cell 交叉驗證 | Abou Hasna 等（VTC 2026） | 【摘】 | 對象是緊急警報；未列入正文參考文獻 |

## 3. O-RAN 安全與零信任（相鄰，重疊低）

| 文獻 | 深度 | 一句話差異 |
|---|---|---|
| Hung 等（OJCOMS 2024、2025） | 【？】 | 驗訊令與存取控制，不驗 KPM 數值 |
| Yu 等（arXiv 2509.03000） | 【全】 | 證明組態未被改，不證數值為真；互補 |
| Alimohammadi 等，xApp attestation（arXiv 2609.24296） | 【摘】 | 同上，對象是 xApp／rApp 軟體 |
| Katsis、Karim、Bertino（arXiv 2511.18568） | 【全】 | **建議**跨 O-RU 交叉驗證遙測但未實作，可作動機 |
| El-Hajj（Future Internet 2025） | 【全】 | 只處理超過 3σ 之偽造 |
| Hashem Eiza 等（2025） | 【？】 | 管誰能存取誰 |
| Ramezanpour & Jagannath，i-ZTA（2022） | 【？】 | 概念架構，以 KPM 作輸入但不驗 KPM |
| Moudoud 等（GLOBECOM 2023 兩篇、OJCOMS 2023） | 【全】 | RL 信任／存取控制，通用入侵資料集、逐筆分類 |
| Ali 等，零信任 O-RAN 綜述（OJCOMS 2025） | 【全】 | 其對 Moudoud「DRL 調門檻」之描述**原文找不到，勿沿用** |
| Janzen 等（WOOT 2024） | 【摘】 | 實測攻破 O-RAN 基站，支持威脅實在性 |
| ORAN-DEFEND（arXiv 2607.06647） | 【全】 | DRL xApp 後門；校準污染結論可互引 |
| Balakrishnan 等（arXiv 2405.03891）、Habler 等（2201.06093） | 【全】／【部】 | 學習式 RAN 元件可被規避 |
| Baguer 等（OJCOMS 2024） | 【全】 | 介面延遲／丟包攻擊，無 KPM 竄改 |
| Gajjar 等（CoNEXT 2025） | 【摘】 | 惡意 xApp 擾動 KPI，非 E2 節點 |
| Aslami 等 CARL（arXiv 2411.10367） | 【摘】 | 持續學習會遺忘 |
| Atalay 等 XRF（arXiv 2212.11465） | 【摘】 | xApp 之 OAuth 已有 |

**規範缺口（SRCS v16 原文核對）**：E2 認證即授權（SEC-CTL-NEAR-RT-2 NOTE）；最小權限要求明文排除 E2（REQ-SEC-AUTHZ-1）；Annex D 之「不可信 E2 節點」威脅只對應內容攻擊與傳輸保護。

## 4. 要處理的不一致（本檔只記錄，未改正文）

1. 正文差異表**沒有 Wu**；參考文獻仍寫 Wu「全文未取得」。現已讀全文，LNCS 17097。
2. 正文 Eghtesad 那列沒寫他們比了規則基線且學習端勝出。
3. 正文差異表「本研究」列仍以學習決策為賣點，與目前結果（學習端無額外好處）不合；等定位定案再改。
4. 正文差異表有「ZT-RIC / OZTrust」，參考文獻**沒有條目**。
5. El-Hajj 正文標題目待核；掃描紀錄之題目為 "Secure and Trustworthy O-RAN Optimization: A Zero-Trust and Federated Learning Framework for 6G Networks"。
6. 11-09 紀錄建議寫「據我們所知首見於 E2 KPM 界內偽造」——**作廢**：Alimohammadi、Rogue Cell 之偽造也可能在界內。
7. NIST IR 8625 內容待核；多處卷期頁碼待補（見下方清單之【待核對】）。

## 5. 完整書目

### 5.1 掃描時讀過但未列入正文參考文獻
Ali 等（doi:10.1109/OJCOMS.2025.3644132）；Moudoud & Cherkaoui（OJCOMS 2023, doi:10.1109/OJCOMS.2023.3313352；GLOBECOM 2023, doi:10.1109/GLOBECOM54140.2023.10437043）；Moudoud、Hamhoum、Cherkaoui（GLOBECOM 2023, pp. 80–85）；Ahmad 等（IEEE Access 2020, doi:10.1109/ACCESS.2020.2984318）；Baguer 等（OJCOMS 2024, 5:4559–4577）；arXiv:2411.10367、2607.06647、2405.03891、2201.06093、2403.04113、2102.08780、2609.24296、2510.18160、2610.40744、2604.24404、2602.10299、2609.15704、2605.24662、2212.11465、2510.19968；ORANalyst（USENIX Security 2024）。

### 5.2 正文參考文獻（自 `thesis_v13.md` 原樣複製）

**O-RAN Alliance 規範**
- O-RAN.WG11.TS.SRCS.0-R005-v16.00 (2026). *Security Requirements and Controls Specifications.*
- O-RAN.WG11.TR.Security-Near-RT-RIC-xApps.0-R005-v07.00 (2025-11). *Study on Security for Near Real Time RIC and xApps.*
- O-RAN.WG11.TR.Threat-Modeling-R005-v09.00 (2026). *Security Threat Modeling and Risk Assessment.*
- O-RAN.WG11.TR.ZTA-R005-v06.00 (2026). *Study on Zero Trust Architecture for O-RAN.*
- O-RAN.WG3.TS.E2SM-KPM-R005-v08.00 (2026). *E2 Service Model (E2SM) KPM.*
- ETSI TS 104 038 V4.1.0 (2024-10) = O-RAN.WG3.E2GAP-R003-v04.01. *E2 interface: General Aspects and Principles.*
- O-RAN.WG3.TS.RICARCH-R005-v09.00 (2026-07). *Near-RT RIC Architecture.*

**3GPP 規範**
- 3GPP TS 33.501 V20.2.0 (2026-06), Rel-20.
- 3GPP TS 23.501 V20.3.0 (2026-09), Rel-20. *System architecture for the 5G System (5GS).*
- 3GPP TS 28.552 V20.4.0 (2026-09), Rel-20. *Management and orchestration; 5G performance measurements.*
- 3GPP TR 33.809 V18.1.0 (2023-09), Rel-18. *Study on 5G security enhancements against False Base Stations.*

**其他規範**
- Rose, S., Borchert, O., Mitchell, S., Connelly, S. (2020). *Zero Trust Architecture.* NIST SP 800-207.
- CISA (2023). *Zero Trust Maturity Model*, Version 2.0.（本文經 ZTA-TR §6.1.2 轉引）
- NIST (2026). *NIST IR 8625: Open Radio Access Network (O-RAN) Near-Real Time RAN Intelligent Controller (RIC) Security.*（簡報引用；條號與內容【待核對】，正文暫未引用）

**學術文獻**
- Alimohammadi, H., Chatzimiltis, S., Mayhoub, S., Shojafar, M., Soleymani, S. A., Akbas, A., Foh, C. H. (2024). "KPI Poisoning: An Attack in Open RAN Near Real-Time Control Loop." *IEEE FNWF 2024*, pp. 712–718.（預印本 arXiv:2505.05537）
- Alimohammadi, H., Mayhoub, S., Chatzimiltis, S., Shojafar, M., Bhutta, M. N. M. (2026). "Toward a Multi-Layer Defence Framework for Securing Near-Real-Time Operations in Open RAN." *IEEE Open Journal of the Communications Society*, vol. 7, pp. 480–497. doi:10.1109/OJCOMS.2025.3650736.（預印本：arXiv:2512.01596v2；本文所引之數值係依預印本核對，正式版之對應數值【待核對】）
- Katsis, C., Karim, I., Bertino, E. (2025). "Zero-Trust Strategies for O-RAN Cellular Networks: Principles, Challenges and Research Directions." arXiv:2511.18568.
- Yu, H., Al Barat, M. M., Xiao, Y., Hou, Y. T., Lou, W. (2025). "Closing the Visibility Gap: A Monitoring Framework for Verifiable Open RAN Operations." arXiv:2509.03000.
- Hung, C.-F., Chen, Y.-R., Tseng, C.-H., Cheng, S.-M. (2024). "Security Threats to xApps Access Control and E2 Interface in O-RAN." *IEEE Open Journal of the Communications Society.* doi:10.1109/OJCOMS.2024.3364840.（卷期頁碼待補：已取得之檔案為接受版）
- Hung, C.-F., Tseng, C.-H., Cheng, S.-M. (2025). "Anomaly Detection for Mitigating xApp and E2 Interface Threats in O-RAN Near-RT RIC." *IEEE Open Journal of the Communications Society*, vol. 6. doi:10.1109/OJCOMS.2025.3546760.
- Janzen, L., Becker, L., Wiesenäcker, C., Hollick, M. (2024). "Oh No, My RAN! Breaking Into an O-RAN 5G Indoor Base Station." *Proc. 18th USENIX WOOT Conference on Offensive Technologies*, pp. 101–115.
- Yang, T., Ranjbar, A., Tan, G., Hussain, S. R. (2026). "Invariant-Guided Logical Testing of Open RAN Controllers." *Proc. 35th USENIX Security Symposium*（prepublication 版）.
- Bradley, K. A., Cheung, S., Puketza, N., Mukherjee, B., Olsson, R. A. (1998). "Detecting Disruptive Routers: A Distributed Network Monitoring Approach." *IEEE Network*, 12(5), 50–60. doi:10.1109/65.730751
- Hughes, J., Aura, T., Bishop, M. (2000). "Using Conservation of Flow as a Security Mechanism in Network Protocols." *Proc. IEEE Symposium on Security and Privacy*, pp. 132–141.
- Liu, F., Cheng, X., Chen, D. (2007). "Insider Attacker Detection in Wireless Sensor Networks." *Proc. IEEE INFOCOM 2007*, pp. 1937–1945. doi:10.1109/INFCOM.2007.225
- Asghar, M., Nieminen, P., Hämäläinen, S., Ristaniemi, T., Imran, M. A., Hämäläinen, T. (2017). "Cell Degradation Detection based on an Inter-Cell Approach." *International Journal of Digital Content Technology and its Applications*, 11(1), 25–33.
- Leinmüller, T., Schoch, E., Kargl, F. (2006). "Position Verification Approaches for Vehicular Ad Hoc Networks." *IEEE Wireless Communications*, 13(5), 16–21. doi:10.1109/WC-M.2006.250353
- van der Heijden, R. W., Lukaseder, T., Kargl, F. (2018). "VeReMi: A Dataset for Comparable Evaluation of Misbehavior Detection in VANETs." *Proc. SecureComm 2018*. arXiv:1804.06701
- Hashem Eiza, M., Akwirry, B., Raschella, A., Mackay, M., Maheshwari, M. K. (2025). "A Hybrid Zero Trust Deployment Model for Securing O-RAN Architecture in 6G Networks." *Future Internet* 17(8), 372. doi:10.3390/fi17080372.
- El-Hajj, M. (2025). 零信任與聯邦學習之 O-RAN 遙測完整性框架. *Future Internet* 17(5), 233.（作者全名、題目與卷期【待核對】）
- Aizikovich, E., Mimran, D., Grolman, E., Elovici, Y., Shabtai, A. (2025). "Rogue Cell: Adversarial Attack and Defense in Untrusted O-RAN Setup Exploiting the Traffic Steering xApp." arXiv:2505.01816v1.
- Ramezanpour, K., Jagannath, J. (2022). "Intelligent Zero Trust Architecture for 5G/6G Networks: Principles, Challenges, and the Role of Machine Learning in the context of O-RAN." *Computer Networks*（卷期頁碼【待核對】）. arXiv:2105.01478.
- Alpern, B., Schneider, F. B. (1985). "Defining Liveness." *Information Processing Letters.*
- Lamport, L. (1977). "Proving the Correctness of Multiprocess Programs." *IEEE Transactions on Software Engineering*, SE-3(2), 125–143. doi:10.1109/TSE.1977.229904.
- Leucker, M., Schallhart, C. (2009). "A Brief Account of Runtime Verification." *Journal of Logic and Algebraic Programming*, 78(5), 293–303. doi:10.1016/j.jlap.2008.08.004.
- Bartocci, E., Falcone, Y., Francalanza, A., Reger, G. (2018). "Introduction to Runtime Verification." In E. Bartocci & Y. Falcone (Eds.), *Lectures on Runtime Verification*, LNCS 10457, pp. 1–33. Springer. doi:10.1007/978-3-319-75632-5_1.
- Hampel, F. R. (1974). "The Influence Curve and Its Role in Robust Estimation." *JASA.*
- Leys, C. et al. (2013). "Detecting outliers: Do not use standard deviation around the mean, use absolute deviation around the median." *J. Experimental Social Psychology.*

**方法與工具**
- Lacava, A., Polese, M., Sivaraj, R., Soundrarajan, R., Bhati, B. S., Singh, T., Zugno, T., Cuomo, F., Melodia, T. (2024). "Programmable and Customized Intelligence for Traffic Steering in 5G Networks Using Open RAN Architectures." *IEEE Transactions on Mobile Computing*, 23(4), 2882–2897. doi:10.1109/TMC.2023.3266642.（ns-O-RAN）
- Lacava, A., Bordin, M., Polese, M., Sivaraj, R., Zugno, T., Cuomo, F., Melodia, T. (2023). "ns-O-RAN: Simulating O-RAN 5G Systems in ns-3." *Proc. Workshop on ns-3 (WNS3 2023)*.（作者、頁碼與 doi【待核對】；Scenario Zero 之 12 UE 設定亦以此為出處【待核對】）
- Schmidt, R., Irazabal, M., Nikaein, N. (2021). "FlexRIC: An SDK for Next-Generation SD-RANs." *Proc. ACM CoNEXT 2021*. doi:10.1145/3485983.3494870.（頁碼【待核對】）
- Hardt, D. (Ed.) (2012). *The OAuth 2.0 Authorization Framework.* IETF RFC 6749. doi:10.17487/RFC6749.
- Schulman, J., Wolski, F., Dhariwal, P., Radford, A., Klimov, O. (2017). "Proximal Policy Optimization Algorithms." arXiv:1707.06347.
- Huang, S., Ontañón, S. (2022). "A Closer Look at Invalid Action Masking in Policy Gradient Algorithms." *Proc. FLAIRS-35*. doi:10.32473/flairs.v35i.130584.
- Raffin, A., Hill, A., Gleave, A., Kanervisto, A., Ernestus, M., Dormann, N. (2021). "Stable-Baselines3: Reliable Reinforcement Learning Implementations." *Journal of Machine Learning Research*, 22(268), 1–8.
- Alshiekh, M., Bloem, R., Ehlers, R., Könighofer, B., Niekum, S., Topcu, U. (2018). "Safe Reinforcement Learning via Shielding." *Proc. AAAI-18*, pp. 2669–2678. doi:10.1609/aaai.v32i1.11797.
- Lanctot, M., Zambaldi, V., Gruslys, A., Lazaridou, A., Tuyls, K., Pérolat, J., Silver, D., Graepel, T. (2017). "A Unified Game-Theoretic Approach to Multiagent Reinforcement Learning." *Advances in Neural Information Processing Systems 30 (NeurIPS 2017)*. arXiv:1711.00832.（頁碼於來源間不一致，未列）
- Eghtesad, T., Vorobeychik, Y., Laszka, A. (2020). "Adversarial Deep Reinforcement Learning Based Adaptive Moving Target Defense." *Proc. GameSec 2020*, LNCS 12513, pp. 58–79. doi:10.1007/978-3-030-64793-3_4.
- Eghtesad, T., Vorobeychik, Y., Laszka, A. (2026). "Adversarial Reinforcement Learning for Detecting False Data Injection Attacks in Vehicular Routing." arXiv:2603.11433.
- Chen, K., Nguyen, T., Sahu, A., Hassanaly, M. (2024; v2 2026). "Adversarial Multi-Agent Reinforcement Learning for Proactive False Data Injection Detection." arXiv:2411.12130.
- Xiao, C., Weng, Y. (2026). "Limits of Residual-Based Detection for Physically Consistent False Data Injection." arXiv:2602.10162.
- Tambe, M. (2011). *Security and Game Theory: Algorithms, Deployed Systems, Lessons Learned.* Cambridge University Press. doi:10.1017/CBO9780511973031.

**方法論文獻（2026-12-03 新增；書目已核對，正文尚未引用）**

> 引用前須先讀過原文之相關段落。各篇之方法與保證不直接套用於本研究；建議引用位置見 `references_survey_20261203.md`。

*O-RAN*
- Wen, H., Yegneswaran, V., Porras, P., Gehani, A., Sharma, P., Lin, Z. (2026). "Towards Bridging the Telemetry Gap for Security Applications in 6G OpenRANs via eBPF." *Workshop on Security and Privacy of Next-Generation Networks (FutureG 2026)*. doi:10.14722/futureg.2026.240040.
- Wu, X., Farooq, J., Li, T. (2026). "Performative Security Games: Strategic Manipulation of Decision-Dependent Distributions in Learning-Based O-RAN Control." *Game Theory and AI for Security (GameSec)*, LNCS, pp. 541–560. doi:10.1007/978-3-032-40367-4_27.（全文未取得，只可引其研究範圍；LNCS 卷號【待核對】）

*可辨識性與可信證據*
- Liu, Y., Ning, P., Reiter, M. K. (2009). "False Data Injection Attacks against State Estimation in Electric Power Grids." *Proc. 16th ACM CCS*, pp. 21–32. doi:10.1145/1653662.1653666.
- Pasqualetti, F., Dörfler, F., Bullo, F. (2012). "Attack Detection and Identification in Cyber-Physical Systems — Part I: Models and Fundamental Limitations." arXiv:1202.6144.
- Fawzi, H., Tabuada, P., Diggavi, S. (2012). "Secure Estimation and Control for Cyber-Physical Systems under Adversarial Attacks." arXiv:1205.5073.

*決策損失與拒答*
- Elmachtoub, A. N., Grigas, P. (2022). "Smart 'Predict, then Optimize'." *Management Science*, 68(1), 9–26. doi:10.1287/mnsc.2020.3922.
- Donti, P. L., Amos, B., Kolter, J. Z. (2017). "Task-based End-to-end Model Learning in Stochastic Optimization." *NeurIPS 2017*. arXiv:1703.04529.
- Geifman, Y., El-Yaniv, R. (2019). "SelectiveNet: A Deep Neural Network with an Integrated Reject Option." *Proc. ICML 2019*, PMLR 97. arXiv:1901.09192.

*受約束學習與保守更新*
- Achiam, J., Held, D., Tamar, A., Abbeel, P. (2017). "Constrained Policy Optimization." *Proc. ICML 2017*, PMLR 70:22–31. arXiv:1705.10528.
- Stooke, A., Achiam, J., Abbeel, P. (2020). "Responsive Safety in Reinforcement Learning by PID Lagrangian Methods." *Proc. ICML 2020*, PMLR 119:9133–9143. arXiv:2007.03964.
- Laroche, R., Trichelair, P., Tachet des Combes, R. (2019). "Safe Policy Improvement with Baseline Bootstrapping." *Proc. ICML 2019*, PMLR 97:3652–3661. arXiv:1712.06924.
- Angelopoulos, A. N., Bates, S., Fisch, A., Lei, L., Schuster, T. (2024). "Conformal Risk Control." *ICLR 2024*. arXiv:2208.02814.（會議版【待核對】）

*適應型攻防*
- Gleave, A., Dennis, M., Wild, C., Kant, N., Levine, S., Russell, S. (2020). "Adversarial Policies: Attacking Deep Reinforcement Learning." *ICLR 2020*. arXiv:1905.10615.
- Tramèr, F., Carlini, N., Brendel, W., Madry, A. (2020). "On Adaptive Attacks to Adversarial Example Defenses." *NeurIPS 2020*. arXiv:2002.08347.
- Pierazzi, F., Pendlebury, F., Cortellazzi, J., Cavallaro, L. (2020). "Intriguing Properties of Adversarial ML Attacks in the Problem Space." *Proc. IEEE Symposium on Security and Privacy*, pp. 1332–1349. doi:10.1109/SP40000.2020.00073.

*情境變化與回饋*
- Bifet, A., Gavaldà, R. (2007). "Learning from Time-Changing Data with Adaptive Windowing." *Proc. SIAM SDM 2007*, pp. 443–448. doi:10.1137/1.9781611972771.42.
- Perdomo, J. C., Zrnic, T., Mendler-Dünner, C., Hardt, M. (2020). "Performative Prediction." *Proc. ICML 2020*, PMLR 119:7599–7609. arXiv:2002.06673.

*評估方法與簡單基線*
- Arp, D., Quiring, E., Pendlebury, F., Warnecke, A., Pierazzi, F., Wressnegger, C., Cavallaro, L., Rieck, K. (2022). "Dos and Don'ts of Machine Learning in Computer Security." *Proc. 31st USENIX Security Symposium*. arXiv:2010.09470.
- Sommer, R., Paxson, V. (2010). "Outside the Closed World: On Using Machine Learning for Network Intrusion Detection." *Proc. IEEE Symposium on Security and Privacy*, pp. 305–316. doi:10.1109/SP.2010.25.
- Pendlebury, F., Pierazzi, F., Jordaney, R., Kinder, J., Cavallaro, L. (2019). "TESSERACT: Eliminating Experimental Bias in Malware Classification across Space and Time." *Proc. 28th USENIX Security Symposium*. arXiv:1807.07838.
- Agarwal, R., Schwarzer, M., Castro, P. S., Courville, A., Bellemare, M. G. (2021). "Deep Reinforcement Learning at the Edge of the Statistical Precipice." *NeurIPS 2021*. arXiv:2108.13264.
- Henderson, P., Islam, R., Bachman, P., Pineau, J., Precup, D., Meger, D. (2018). "Deep Reinforcement Learning That Matters." *Proc. AAAI-18*, 32(1). doi:10.1609/aaai.v32i1.11694.
- Engstrom, L., Ilyas, A., Santurkar, S., Tsipras, D., Janoos, F., Rudolph, L., Madry, A. (2020). "Implementation Matters in Deep RL: A Case Study on PPO and TRPO." *ICLR 2020*. arXiv:2005.12729.（預印本題名作 "Deep Policy Gradients"；會議版題名【待核對】）
