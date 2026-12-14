# E42：拿掉 LTE 錨點之驗證器（規格 v0，2026-12-13）

使用者 12-13 決定：系統不再以 LTE 錨點（cell 1）為信任根。理由：(1) 5G 專網多為 SA，沒有 LTE 錨點，以錨點為參照之結果只適用於 EN-DC／NR-DC；(2) 「錨點比 gNB 可信」只是假設。使用者指示：C1 為主線、C2 為對照，寫腳本跑完 seed 後先看結果，**不改正文**。

## 1. 錨點目前進入驗證器之三處（程式查核）

| 處 | 程式 | 用途 |
|---|---|---|
| (a) 身分檢查之參照 R(t) | `simple_locate.ci_scope_last(mm, anchor, …)`（E41 以此取代 `ci_scope_v21`）；`game_core_hf.View` 自 `D["ci"][k][1]` 取得 | 多報（U − R）定位到列名節點；少報（R − U）以 last-record 定位 |
| (b) 初始接取紀錄 | `ho_fusion_v21.init_timeline(anchor_events, T, anchor_lists)`；檔 `R12_anchor_events.txt` | 少報 UE 無換手事件時之歸屬；錨點名單不含該 UE 時失效 |
| (c) D2 範圍 | `ho_fusion_v2.d2_scope(teleports, anchor_prev, anchor_cur)` | UE 前後兩窗皆在錨點名單 → 只 hold 來源與目的，否則 hold 全部 |

換手事件（`EnbHandoverStart/EndStats`）不是錨點名單；威脅範圍（攻擊者只控制 KPM 組裝點，控制事件可信）下其可信性與錨點無關，E42 不改。

## 2. 三個變體（防禦端只換參照；攻擊腳本完全相同）

令 P = 已登記 UE 集合 = {1, …, N_KNOWN}（D-50PH 為 50；NPN 前提「已登記之裝置母體已知」，正文第 103 行既有）。

- **A（現行，錨點）**：不改。須重現 E41.json 之 S0／S1／S2 計數（E42-K1）。
- **C1（核心網登記＋連線狀態）**：R(t) := P；(b) 之事件來源改稱核心網之初始接取紀錄（同一筆資料：UE 第一次接上之 gNB），失效條件中之「不在錨點名單」改為「不在 P」；(c) 以 P 代替錨點名單。前提：核心網可信、已登記裝置在評估期間保持連線（模擬成立）、核心網資料送達 xApp 之方式未驗證。
- **C2（無可信名單、無連線狀態）**：只保留「未登記 UE」檢查：U(t) − P 中之 UE 定位到列名節點；**不檢查少報**（不知何 UE 應在線上），故 (b) 不被防禦端使用；(c) 以 gNB 名單聯集 U(t−1)、U(t) 代替錨點名單（攻擊者可影響）。不新增重複列名規則（現行設計亦無；乾淨資料每 seed 15–28 個 UE-窗重複列名）。

實作：包裝 `View.__init__`，於建構前把 `D["ci"][k]` 之第二欄換成 P（C1）或 U(t)（C2），不改呼叫者之 D；C2 另把 `ci_scope_v21` 換成只做「U − P」之函式。攻擊之 `script.edit` 仍以原 `init`（未動）產生，故三變體之攻擊相同。

## 3. 環境與指標（同 E41）

held-out 4208–4215；last-record 定位、等一窗、SR 偵測端（規則下限）；情境 = E41 之 clean ＋ 9 種攻擊（del1／del2／del4 causal_own、fab1〔未登記 IMSI〕、×0.8、×0.6、×1.5、漂移 1 %/s、del1＋×0.6）。政策 S0 none／S1 hard（只用硬性證據）／S2 strict。指標：tampered_admitted、lure、other_node_excluded、availability、regret；計數與 E41 同定義。

## 4. 檢查（失敗即停，不調參）

- **E42-K0（輸入）**：每 seed 每窗 `D["ci"][k][1]` == P；同時列出乾淨窗 U(t) == P 之窗數。範圍：開發 4200–4207、held-out 4208–4215、D-S12 4200–4207（若可載入）。**不等時不停**，列為結果（C1 等價性之前提）。
- **E42-K1**：A 之 S0／S1／S2 計數（win、node_n、node_ex、atk_n、atk_adm、tam_n、tam_adm、opp、lured、avail）逐 seed 逐情境 = E41.json；不等即停。
- **E42-K2**：每變體每窗 S2 准入 ⊆ S1 准入（同 E41-K2）。
- **E42-K3**：包裝不改呼叫者之 D（建構後 `D["ci"]` 與建構前相同物件內容）。

## 5. 事前預期（寫於執行前；結果不符時照實報告，不改定義）

- K0 若全等：C1 之全部計數應與 A 相同（等價），此時「拿掉錨點」對現有結果之影響僅為前提之改寫。
- C2：刪除攻擊（del1/2/4、del1＋×0.6）之 S1 tampered_admitted 預期大幅上升（少報不再被檢查；換手一致性 D2 是否仍擋住部分刪除，未知）；fab1（未登記 IMSI）預期仍擋住；延遲攻擊與乾淨之數字預期不變或接近。

## 6. 輸出

`data/results/phase2/e42_anchor_free/`（存在即拒絕覆寫）：`E42.json`（by_seed × variant × 情境 × 政策）、`K0_inputs.txt`、`E42.log`、`E42_code.md5`。判讀表由 `scripts/e39/e42_judge.py` 產生 `judge_E42.txt`。

## 7. 不做

不改正文、碩論、簡報；不重收資料；不新增攻擊型態（重新列名已登記 UE 之捏造，三變體皆為盲點，維持限制）。

## 8. 執行紀錄（2026-12-13）
- 執行：`scripts/e39/e42_anchor_free.py`（3 workers，1,567 s）；輸出 `data/results/phase2/e42_anchor_free/`（E42.json、K0_inputs.txt、E42.log、E42_code.md5、judge_E42.txt〔`e42_judge.py`〕）。
- 檢查：K0 24/24 seed（開發、held-out、D-S12）每窗錨點名單 = P 且乾淨聯集 = P；K1（A 重現 E41 計數）、K2、K3 通過。
- 與規格之差異：無。判讀見 `judge_E42.txt`；結果摘要寫入 `E39_E41_results.md` 前須使用者看過（使用者指示先看結果）。
