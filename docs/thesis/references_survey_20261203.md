# 方法論文獻：建議引用位置（2026-12-03）

- 來源：使用者提供之 28 篇 survey（其他 AI 整理）。書目由本專案以 arXiv、Crossref、PMLR、NDSS 頁面核對。**只核對了書目，未讀全文**；下列用途取自 survey，引用前須讀原文。
- 28 篇中 5 篇 v13 已有（KPI Poisoning、Rogue Cell、多層防禦框架、Katsis、PSRO），維持原條目；新增 23 篇。

## 核對時更正或發現
1. TELERAN 之 DOI：survey 寫 10.14722/futureg.2026.23040，查無此 DOI；Crossref 登記為 10.14722/futureg.2026.240040，作者 6 人。
2. KPI Poisoning 與多層防禦：survey 以 2025 預印本列；依 CLAUDE.md 維持 FNWF 2024 與 OJCOMS 2026。
3. Engstrom：預印本題名與 survey 所列不同，會議版待核對。
4. Wu et al.（GameSec 2026）：只有摘要；Crossref 出版日 2026-10-13，LNCS 卷號未查到。

## 建議引用位置
| 位置 | 文獻 | 支持的說法 |
|---|---|---|
| 第二章威脅模型 | Pierazzi | 攻擊者能改什麼，須依介面限制寫清楚 |
| 相關研究表 | Wen、Wu、Liu 2009 | 證據來源；O-RAN 賽局之先例；假資料可繞過殘差檢查。不可宣稱首創 |
| 4.4（定位與 hold） | Pasqualetti、Fawzi | 「偵測到」不等於「知道是誰」 |
| 4.7（S_i 限制、簡單基線） | Sommer、Arp | 異常不等於攻擊；要有簡單基線 |
| 4.12（決策重放） | Elmachtoub、Donti、Geifman | 看決策損失；安全與可用性並列 |
| 5.3 與訓練設定 | Achiam、Stooke、Laroche | 訓練目標與可用性限制須一致。本研究非 CPO／SPIBB，不借用其保證 |
| 5.4、5.7 | Tramèr、Gleave | 每個防禦要有針對它的攻擊者；沒找到攻擊不等於安全 |
| 5.7、5.8 評估 | Henderson、Agarwal、Engstrom、Pendlebury | 多種子、區間、實作細節、資料切分 |
| 第六章限制 | Bifet、Perdomo、Angelopoulos | 情境變化、決策回饋、校準之前提；皆未在本研究實作 |
