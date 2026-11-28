# 提案：T⁺／TL⁺ 觀測組與攻擊者池（2026-11-29，待使用者決定；未寫程式、未凍結）

路徑以 `xapps/verification/` 為根。

## 0. 參照

| 項目 | 值 | 出處 |
|---|---|---|
| 舊觀測（R／T／TL） | 每格 12 維：有紀錄、S_i 可得、z/τ_S0（上限 4）、peer/6、d1_z/10、D1 強度、定位未確認、判定 one-hot 5；目前＋歷史 5 窗 = 72；T／TL 另加門檻 2 = 74 | `adversarial/game_core_hf.py:205-207`、`Episode.det_obs`；`game_core.py:44` `K_HIST = 5` |
| T⁺ 之既定內容 | 舊觀測＋有正負號之對數殘差、自身延遲水準、歷史 10 窗；一個整體版本；缺值用遮罩、不補 0；正規化只由訓練 seed 估計 | `docs/thesis/defense_spec_v2_draft.md` §3 |
| S_i 之節點值與參照 | `percell_uemed`：tgt = 該 cell UE 延遲中位數；ref = 各 peer cell 中位數之中位數；peer < MIN_PEER 或無有效值 → unavailable；z = \|tgt − ref\| / s | `residuals/zt_kpm_xapp.py:309-333` |
| 初始攻擊者（E19） | step ×0.6、step ×0.8、drift 1 %/s（只有調低） | `adversarial/psro.py` `A0_SPEC` |
| 名單腳本（本次接入） | del1／del4 causal_own、del1 fixed、fab1、fab3 | `psro.py` `LIST_SPEC` |
| 未知攻擊評估集 | E29：不規則 ↓／↑、step ×1.2／×1.5、drift ↑（J5；不得入訓練池） | `E30_coevolution_spec.md` §0 |
| 攻擊者 reward | 被選中且非最佳 +1；low-trust −0.1；rejected −1；hold 0 | E30 §0、§2b |
| Round 0（D0 = 規則 v2；開發值） | u_atk：drift 0.4326、step0.6 0.1378、step0.8 0.0519；del1 causal_own −0.0693、del1 fixed −0.5166、del4 causal_own −0.7859、fab1 −1.0、fab3 −1.0；名單腳本之誘導 0–1 次；σ_A = drift 單一 | 新機器 `~/zt_dev/game_hf/out/ref_round0_v2.json`、`g4_v2.log` |

## 提案 A：T⁺／TL⁺ 觀測組

每格 15 維 = 舊 12 維＋下列 3 維；歷史 10 窗；共 11 × 15 = 165，TL⁺／T⁺ 另加門檻 2 = 167。

1. **有值遮罩** m：tgt、ref 皆可得且皆 > 0 時 1，否則 0（m = 0 時下兩維填 0，由遮罩區分）。
2. **有號對數殘差** r = ln(tgt / ref) / s_r，截於 ±10；s_r = 1.4826 × MAD（訓練 seed 全部 (節點, 秒) 之 ln(tgt/ref)）。
3. **自身延遲水準** l = ln(tgt / m_tr) / s_l，截於 ±10；m_tr、s_l = 訓練 seed 節點值之中位數與其對數之 1.4826 × MAD。

- 正規化參數沿用 `SeedData` 之排除方式（排除該 seed 與測試 seed）。
- 只用窗 w 與先前窗；不含窗 w+1 特徵（E30 §2b）。
- 舊觀測版本保留並列；TL⁺ − TL 只歸因於「這組觀測改動」。
- 待實作時核對：tgt ≤ 0 之筆數（報告，不改規則）。

## 提案 B：攻擊者池

**建議 B-1：訓練池只放 delay 攻擊；名單腳本作固定評估組，不進 meta-solver。**

- 訓練池初始：step ×0.6、step ×0.8、drift ↓（與 E19 相同，可對照）；之後加學習型 delay 攻擊者。
- 名單腳本：每輪結束對當時 σ_D 逐一重放，報攔阻、正常節點連帶損失、可用性代價（§2b (3)）。
- E29 集合只作評估（J5）。
- 理由：現行攻擊者 reward 只衡量誘導與被偵測；名單腳本之目的是連帶停用，Round 0 之誘導 0–1 次、u_atk 全為負，放進池內之權重反映不了其危害。行為特徵（§4）對名單腳本亦無定義。
- 代價：偵測端最佳回應不會對名單攻擊訓練；不得宣稱其適應名單攻擊。

B-2（替代）：名單腳本進初始池。需另定攻擊者 reward（納入連帶損失）與名單攻擊之行為特徵，屬擴充賽局。

**訓練池缺調高方向**：A0 只有調低；是否加入 step ×1.2 會使其不再是 E29 之未知攻擊。建議不加（保持 J5 之未知性），於限制寫明。

## 3. 另一個須決定：捏造攻擊造成之集合外列

固定評估集合（E30 §2b (2)）規定「攻擊下出現集合外之註記節點 → 停止回報」。接入檢查因此停止：`list_fab1`，seed 4207、cell 8、窗 215（該節點於乾淨資料無成員、無樣本，捏造 UE 使其被定位）。獨立對照（v2）顯示全部情境合計 2 筆（fab1、fab3 各 1，皆 seed 4207）。

建議：固定集合與分母不變；集合外註記列**不計分**，逐情境報筆數與其使用結果（定位 → 不准入）。替代：停用 fab 情境，或把集合改為全部 7 節點 × 全部窗（改變所有指標之分母）。
