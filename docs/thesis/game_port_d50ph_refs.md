# 50 UE 賽局接入：參照清單與接口草案（2026-11-29，草案，未凍結、未寫程式）

範圍：把 E30 賽局環境接到 D-50PH ＋ ho_fusion（v2／v2.1）。融合版本未凍結前只做接口與等價檢查，不訓練。

## 1. 現行程式中綁定舊資料／舊融合之處

路徑以 `xapps/verification/` 為根。

| 位置 | 現況 | 接入時需改為 |
|---|---|---|
| `adversarial/game_core.py:28-33` | 只接受 `d30`、`d30p`、`d30p1` | 加入 `d50ph`（`residuals/datasets.py:51-54`） |
| `game_core.py:81-117` `SeedData` | 以 `X.run_xapp` 於乾淨資料取成員關係證據；信任根 `X.TrustAnchor` | `H.load_seed`（`residuals/ho_fusion.py:213`）；尺度與 D1 基線以 leave-one-seed-out（寫法同 `residuals/run_D50PH_v2_compare.py` 之 `G["scale"]`、`ho_fusion.py:203,311`） |
| `game_core.py:101,103` | C_i 為全場基數檢查 | `V.ci_scope`／`W21.ci_scope_v21` 之 located／held |
| `game_core.py:207-231` `floor_at` | `verify_si` ＋ `fuse_detail(ci, run, si, d2, d1, d1_ev, j)` | `residuals/ho_fusion_v21.py` `run_seed_v21` 之合併順序：located → reject；own = rejected → reject；held／d2_held → reject（insufficient）；其餘依 own。own = `fuse_detail("conserved", 0, si, "normal", d1, d1_ev, c)` |
| `game_core.py:134` `ev_h` | 各 τ_H 格點重跑 `run_xapp` | 各格點重算 levels → `verify_hi_d1_uebound` |
| 節點集合 `sd.nodes` | 有上報之 cell | 每窗 `members ∪ sampled ∪ located`（可含無樣本節點） |
| `game_core.py:479-494` `ScriptedAttack`／`A0` | 只乘 delay | 另加名單腳本攻擊（刪除／捏造），不給學習型攻擊者 |

## 2. 不變性（決定哪些可預先計算）

- 只改 delay：located／held／d2_held／D1 只依名單與事件，與乾淨資料相同，可預算；S_i 逐步重算。
- 名單腳本攻擊：會改 serving、D1 停留與 `streak`（跨窗狀態），須以改後之 `D` 整段重算（做法同 `run_D50PH_v2_worstcase.py` 之 `apply`），不可只改單窗證據。

## 3. 等價檢查（寫環境前先定，任一不過即停）

- G-0：無攻擊、凍結門檻下，環境之逐 (窗, 節點) 判定與 `run_seed_v21` 註記逐位相同（8 seed）；`init = {}` 時另須等於 `run_seed_v2`。
- G-1：注入 delay 後，環境判定與以注入後資料整段呼叫 `run_seed_v21` 相同。
- G-2：名單腳本攻擊下同 G-1。
- G-3：held／located 之節點，任何偵測端動作皆不能變成准入。

## 4. 需使用者決定（本文件不預設）

1. **發布時點**：v2 之歸屬使用窗 k+1 之事件，held／located 或 D2 待決之窗晚一窗發布（`published_at_window`）。現行攻擊者觀測（`adversarial/env_kpm_game.py` `attacker_obs`）於窗 k 讀得到 k−1 之判定；晚發布者屆時尚未產生。偵測端之證據同樣晚一窗。需定義兩端各自在何時看得到什麼。
2. **hold 之 reward**：現行 `det_reward`（`game_core.py:293-305`）只有 trusted／low-trust／rejected（abstain 併 low-trust）。hold 之使用結果為不准入、判定為 insufficient；學習者不能解除。它在 u_det 中按 rejected 或按不准入計分，會改變同分母比較之數值。
3. 融合版本（v2 或 v2.1，及 Δ_A）：待本次比較與凍結。

## 5. 不需改者

7 個 mmWave 節點故 `peer / 6.0`（`game_core.py:318,377`）不變；τ 格點、動作空間、PSRO 外殼（`psro.py`）之結構不變（其資料與快取鍵需另行核對，尚未逐行檢查）。
