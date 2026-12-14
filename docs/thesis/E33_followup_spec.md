# E33 後續（2026-12-09）：規格

事後設計（已看過 E33 第二階段全部結果）。使用者 2026-12-09 指示八項；本檔記錄各項之口徑。結果寫入各項之結果檔。不改任何已凍結物；E30 佇列維持暫停；不 commit。

| 項 | 內容 | 狀態 |
|---|---|---|
| A1–A3 | 只讀既有輸出之分析：逐 seed 差與信賴區間、L 超出上限之構成、適應型攻擊下之決策損失 | §A（本檔、`E33_followup_results.md`） |
| B | S1–S5 之窮舉檢查 | `S1S5_check_spec.md`（另檔） |
| C | E32 於新 seed 4208–4215 之正式判定 | `E32_results.md` 續（§6 已先寫定） |
| D | 非 RL 學習對照 | `E37_nonRL_control_spec.md`（另檔） |
| E | 放寬攻擊者改值範圍後重訓 | `E38_wide_range_spec.md`（另檔） |
| F | OAI 介面整合 | **todo，不做**（使用者 12-09） |

## §A 分析口徑
- 單位為 seed（8 個），t 區間 df = 7；另列 bootstrap（seed 重抽 10,000 次，種子 0）。不作顯著性檢定。差為百分點。
- A1：E_L−E_R、E_L−E_D0、E_R−E_D0；開發之 E 為各 seed 當保留 seed 之 fold 平均（同 `report.json main.per_seed`）。
- A2：每個模型（開發 24、新 seed 192）取 4 個重放（乾淨、3 個利用者）中最大之超出量，分類「只超出 rejected／只超出不判 trusted／兩者」；並列只在乾淨重放即超出之模型數、依更新次數分組之違反數。
- A3：攻擊起點後之導向相對 regret（同 RQ3 口徑，每個有選擇之決策）；每臂用自己的 3 個利用者；與同防禦乾淨 regret 並列。
- 腳本 `xapps/verification/adversarial/e33_followup_analysis.py`；輸出 `data/results/phase2/e33_followup/followup.json`。
