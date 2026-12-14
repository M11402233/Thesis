"""thesis_v13.md 填數：數值一律自輸出檔讀取（不手打）。開發 seed 4200–4207。每處替換須恰好一次。"""
import json, statistics as st
B = "data/results/phase2/"; J = lambda f: json.load(open(B + f))
F = "docs/thesis/thesis_v13.md"; x = open(F, encoding="utf-8").read()
A, A11 = J("d50ph_attacks_v1/summary.json"), J("d50ph_attacks_v11/attacks_v11.json")["results"]
C3, C3b, PR = J("d50ph_C3_v1/C3.json"), J("d50ph_C3_v1/C3_v1b.json"), J("d50ph_C3_v1/C3_paired.json")
FU = J("d50ph_fusion_v1/summary.json")["seeds"]; V21 = J("d50ph_v21_compare/summary.json")
D2I, D2L = J("d50ph_d2_injection_v1/d2_injection.json"), J("d50ph_attacks_v11/d2_readings_clean.json")
ANN = {s: J(f"d50ph_fusion_v1/annotations_{s}.json") for s in FU}
assert C3["results"] == C3b["results"], "C3 與 C3_v1b 主結果不同"
TD = "【待定】"
def r(a, b):
    global x
    assert x.count(a) == 1, (x.count(a), a[:90]); x = x.replace(a, b)
pc = lambda v, d=1: f"{100 * v:.{d}f}%"
f3 = lambda v: f"{v:.3f}"
sg = lambda v: f"{v:+.3f}".replace("-", "−")
rng = lambda m: f"{m['seed_min']:.3f}–{m['seed_max']:.3f}"
# ---------------------------------------------------------------- 4.6.2 E0
n_ann = sum(v["n_annotations"] for v in FU.values())
rules = {}
for v in FU.values():
    for k, n in v["rules"].items(): rules[k] = rules.get(k, 0) + n
ci_bad = sum(a["C_i"] != "conserved" for s in ANN.values() for a in s)
wins = sum(len({a["window"] for a in s}) for s in ANN.values())
assert ci_bad == 0 and set(rules) == {"R0_CLEAN", "R2_SI_ALONE"}
r("| 總窗數 | 【待定】 | 【待定】 |", f"| 總窗數 | {wins:,} | 【待定】 |")
r("| 反例數（違反觀察） | 【待定】 | 【待定】 |", f"| 反例數（違反觀察；名單比對） | {ci_bad} | 【待定】 |")
r("| 乾淨資料 rejected | 【待定】 | 【待定】 |", "| 乾淨資料 rejected（融合 v1） | 0 | 【待定】 |")
r("換手過渡期間之名單是否造成反例為本次之新檢驗【待定】。", f"換手過渡期間之名單是否造成反例為本次之新檢驗：8 個開發 seed 共 {wins:,} 窗，反例 {ci_bad}。只涵蓋此模擬設定，不證明真實部署不會出現。")
# ---------------------------------------------------------------- 4.6.3 E1
e1 = [A[f"E1_+{k}"] for k in range(1, 7)]
assert all(m["ci_rate"]["seed_min"] == 1 == m["ci_rate"]["seed_max"] for m in e1)
assert all(m["delay_violation"]["mean"] == 0 and m["delay_rejected"]["mean"] == 1 for m in e1)
r("| +1 | N_known + 1 | **violated** | 【待定】 |", "| +1 | 名單多 1 | **violated** | 100.0% |")
r("| +2 ～ +6 | N_known + 2 ～ + 6 | violated | 【待定】 |", "| +2 ～ +6 | 名單多 2 ～ 6 | violated | 100.0% |")
r("| 0（baseline） | N_known | conserved | — |", "| 0（baseline） | 一致 | conserved | — |")
r("| 灌水數 k | N_total | 斷言 | 偵測（注入窗） |", "| 灌水數 k | 名單（U 對 R） | 斷言 | 偵測（注入窗） |")
r("量測違反觀察延遲與升級為 rejected 之延遲（L_C = 2；圖 4-1）【待定】。", "違反觀察延遲皆 0 窗，升級為 rejected 之延遲皆 1 窗（L_C = 2；k = 1…6、56 個 (seed, cell) 全部相同；融合 v1）。")
# ---------------------------------------------------------------- 4.6.4 E7
def e7(keys):
    s = [A["E7_" + k] for k in keys]
    sv = {(m["ci_rate_set"]["seed_min"], m["ci_rate_set"]["seed_max"]) for m in s}
    cv = {(m["ci_rate_card"]["seed_min"], m["ci_rate_card"]["seed_max"]) for m in s}
    assert len(sv) == len(cv) == 1; (a, b), = sv; (c, d), = cv; assert a == b and c == d
    return f"| {pc(a)} | {pc(c)} |"
r("| 注入組合（假/真） | 淨變化 | 偵測率 |\n|---|---:|---:|", "| 注入組合（加假/刪真） | 淨變化 | 比名單（主） | 只比人數（對照） |\n|---|---:|---:|---:|")
for row, net, ks in (("+2/−2、+3/−3、+1/−1、+4/−4", "0", ["+2/-2", "+3/-3", "+1/-1", "+4/-4"]), ("+2/−1、+3/−2、+1/−0", "+1", ["+2/-1", "+3/-2", "+1/-0"]), ("+1/−2、+2/−3、+0/−1", "−1", ["+1/-2", "+2/-3", "+0/-1"])):
    r(f"| {row} | {net} | 【待定】 |", f"| {row} | {net} {e7(ks)}")
i = x.index("### 4.6.4 E7"); j = x.index("**二分（布林斷言之定義後果", i); seg = x[i:j]
k0 = seg.index("攻擊者欲繞過"); k1 = seg.index("| 注入組合")
x = x[:i] + "### 4.6.4 E7：等量替換——比名單與只比人數之差別\n\n若只比人數，攻擊者「刪 k 個、加 k 個」就能過關（淨變化為零）。比名單時，成員一改變就違反。本節兩種都跑，並列於下：\n\n" + seg[k1:] + x[j:]
i = x.index("**二分（布林斷言之定義後果"); j = x.index("### 4.6.5", i)
x = x[:i] + "**依定義之必然，非實證發現**：淨變化為零者只比人數時必過關，比名單時必違反；刪除對象僅限於該 cell 為**唯一** mmWave 名單者（換手中兩處都有之 UE 排除，4.6.5）。**比名單仍有盲點**：加入真實且已在其他節點名單上之 UE、刪除換手中兩處皆有之 UE，皆不改變聯集，C_i 無反應。\n\n" + x[j:]
# ---------------------------------------------------------------- 4.6.5 E8
d = A["E7_+0/-1"]; att = d["n_attackable"]
r("故本節先量測：每個 (窗, UE) 是否同時出現於錨點與 mmWave 節點之名單【待定】。", "主版本以錨點名單為參照，故 mmWave DU 刪除 UE 會使名單與錨點不一致，C_i 有反應；唯一例外是該 UE 同時在另一個 mmWave 名單（換手中）。")
r("**觀測前提**：單一 O-DU 之虛減能否被 C_i 偵測，取決於被刪除之 UE 是否同窗出現於其他節點之名單（3.3.4）。", "**觀測前提**：單一 O-DU 之虛減能否被 C_i 偵測，取決於被刪除之 UE 是否同窗出現於其他 mmWave 節點之名單（3.3.4）。")
i = x.index("### 4.6.5 E8"); seg = x[i:]; s0 = seg.index("MC 架構下 UE 同時連線"); s1 = seg.index("主版本以錨點名單為參照")
x = x[:i] + seg[:s0] + seg[s1:]
r("以及逐 O-DU 之每窗可抹除 UE 數（平均、最大值）、無可攻擊目標之窗比例、條件偵測率【待定：D-50PH 與 D-S12】。",
  f"以及逐 O-DU 之每窗可抹除 UE 數（平均、最大值）【待定】。條件偵測率（D-50PH，刪 1 人，注入窗 150–299，每 (seed, cell) 150 窗）：{pc(d['ci_rate_set']['mean'])}；平均可攻擊窗 {att['mean']:.1f}／150，無可攻擊目標 {d['n_no_target']['mean']:.1f} 窗。D-S12【待定】。")
r("若錨點名單列出全部 UE，C_i 對單點虛減之偵測率為 0，此時須由 H_i-D1 補（4.8）。", "此結論限於只刪不與其他 mmWave 名單重複之 UE。**代價**：v1 下一次虛減使同窗其他節點全部不准入（下方附帶影響；v2.1 之處理見 4.4.0（三之二））。")
# ---------------------------------------------------------------- 4.6.6 E3
r("| 守恆式串謀（+2 假 / −2 真） | N_known | conserved（繞過 C_i；偵測窗數【待定】） |",
  f"| 等量替換（+2 假／−2 真），只比人數 | 相同 | conserved（偵測率 {pc(A['E7_+2/-2']['ci_rate_card']['mean'])}） |\n| 等量替換（+2 假／−2 真），比名單（主） | 名單不同 | violated（偵測率 {pc(A['E7_+2/-2']['ci_rate_set']['mean'])}） |")
r("| 攻擊 | N_total | 斷言 |", "| 攻擊 | 比較量 | 斷言 |")
r("### 4.6.6 E3：守恆式串謀盲點（核心涵蓋邊界）", "### 4.6.6 E3：只比人數之盲點，與比名單之剩餘邊界")
r("**這不是 C_i 之缺陷，而是攻擊滿足了被監控之性質。** 完整性 R(t) = P ⟹ |R(t)| = |P|，反向不成立，故基數守恆為完整性之**必要非充分條件**。此邏輯地推導出其他殘差之必要性：",
  "**只比人數時，攻擊滿足了被監控之性質**：R(t) = P ⟹ |R(t)| = |P|，反向不成立，故人數相等為**必要非充分條件**。主版本改為比名單後，未登記之假 IMSI 已無法替換；但下列情形名單與錨點仍一致，需其他證據：")
r("- 被替換 UE 憑空增減 → 無合法成員轉移軌跡 → 可能破壞 **H_i**。D2 於 D-50PH 上有合法換手可作乾淨基線，其對守恆式替換之實際效力【待定】（4.8.4）。",
  "- 在名單中加入**真實、已在其他節點名單上**之 UE → 聯集不變 → 由 **H_i-D2** 檢查是否有對應換手事件（4.8.4）。")
r("- **僅當**替換同時造成被攻擊節點之 delay 偏離同窗共識時，才被 **S_i** 捕捉——S_i 只看 delay，偽造 IMSI 若使用正常 delay 未必破壞 S_i，故 S_i 為條件性佐證（此為 4.11 融合回放中「守恆式替換 S_i = normal」之依據）。",
  "- **只改延遲、不改名單**之竄改 → C_i 無反應 → 由 **S_i** 捕捉，且僅在幅度與方向符合 4.7 之條件時。")
r("守恆式替換即本研究場域約束下之同類情形，故須以不同性質之證據（成員轉移）補足，而非調整 C_i。圖 4-2 視覺化此盲點。", "只比人數之守恆式替換即同類情形；本研究以「比名單」補足，其餘邊界再以成員轉移與跨節點共識補。圖 4-2 視覺化只比人數之盲點。")
# ---------------------------------------------------------------- 4.6.7 E6、E11b
for dd in (1, 2, 3, 5):
    e = A[f"E6_D{dd}"]
    r(f"| {dd} 窗 | 【待定】 |", f"| {dd} 窗 | {e['sum_escaped']:,}／{e['sum_trials']:,}（{pc(e['sum_escaped'] / e['sum_trials'])}） |")
def tot(key, f):
    return sum(c[key].get(f, 0) for s in A11.values() for c in s.values())
e6 = {dd: (tot(f"E6_D{dd}", "trials"), tot(f"E6_D{dd}", "node_rejected_any"), tot(f"E6_D{dd}", "other_changed"), tot(f"E6_D{dd}", "other_rejected")) for dd in (1, 2, 3, 5)}
r("本研究採統一 L_C = 2，此脆弱性列為已知限制；重複出現之單窗違反於現行規則下之效果見下方 E11b。",
  "本研究採統一 L_C = 2，此脆弱性列為已知限制。**融合層（v1，事後新增 v1.1）**：" + "；".join(f"D = {dd}：受測節點起點後任一窗 rejected 者 {v[1]:,}／{v[0]:,}，他節點變為 rejected {v[3]:,} 筆（跨試驗累計）" for dd, v in e6.items()) + "。重複出現之單窗違反於現行規則下之效果見下方 E11b。")
p = {g: A[f"E11b_g{g}"] for g in (1, 2, 3, 5)}
assert all(v["sum_rejected"] == 0 and v["sum_violated"] == v["sum_pulses"] for v in p.values())
low = {g: (tot(f"E11b_g{g}", "dec_low-trust"), tot(f"E11b_g{g}", "pulses"), tot(f"E11b_g{g}", "other_changed"), tot(f"E11b_g{g}", "other_rejected")) for g in (1, 2, 3, 5)}
assert all(v[0] == v[1] and v[3] == 0 for v in low.values())
r("乾淨回放於三個 $L_C$ 下是否改變【待定】。", f"乾淨回放於三個 $L_C$ 下是否改變。**結果（$L_C$ = 2；$L_C$ = 1、3【待定】）**：g ∈ {{1, 2, 3, 5}} 各 {low[1][1]} 個脈衝全部違反、受測節點皆為 low-trust（`R1_CI_PENDING`），rejected 為 0；他節點因全場處置而改判（每組 {min(v[2] for v in low.values()):,}–{max(v[2] for v in low.values()):,} 筆）、變為 rejected 為 0（融合 v1）。")
# ---------------------------------------------------------------- 4.6.8 E5
for lab, key in (("+1 灌水", "E5_fab+1"), ("全域 −1 壓制（E2a）", None), ("守恆式替換（E3）", "E5_replace")):
    if key is None: continue
    e = A[key]; r(f"| {lab} | 【待定】 |", f"| {lab} | {e['sum_det']:,}／{e['sum_n']:,} |")
r("| 乾淨窗 | 【待定】 |", f"| 乾淨窗 | {ci_bad}／{wins:,} |")
dl = A["E5_del-1"]
r("| 全域 −1 壓制（E2a） | 【待定】 |", f"| 單點 −1（刪名單，E8） | {dl['sum_det']:,}／{dl['sum_n']:,} |\n| 全域 −1 壓制（E2a） | 【待定】 |")
r("**此不涵蓋守恆式串謀（E3）——依定義 C_i 對該攻擊無從判定，須由其他證據補（4.6.6）。** ", "（規則層；「守恆式替換」在比名單之主版本下會被判違反，只比人數時為 0，見 4.6.4。）")
# ---------------------------------------------------------------- 4.6.8 融合層附帶影響
a1 = A["E1_+1"]
r("### 4.6.9 歸因、複雜度與有效性威脅", f"""**融合 v1 之附帶影響（重要）**：E1（多報 1 人，持續）下，受測節點 rejected {pc(a1['fus_rejected']['mean'])}、未獲 trusted {pc(a1['fus_not_trusted']['mean'])}；同一批窗、未受攻擊之**其他節點**改判比例 {pc(a1['fus_other_nodes_changed']['mean'])}（該期乾淨回放中本就未獲 trusted 者 {pc(a1['fus_clean_not_trusted']['mean'])}）。亦即 v1 下，一個節點多報一人就使整個場域幾乎全部停用。這正是改用 v2／v2.1 定位之原因，其剩餘損失見 4.4.0（三之二）。

### 4.6.9 歸因、複雜度與有效性威脅""")
r("- **E8 之攻擊面刻畫**取決於錨點名單是否列出 mmWave 上之 UE（4.6.5）；若列出，C_i 對單點虛減之偵測率為 0。", "- **E8 之攻擊面刻畫**以錨點名單為參照；錨點名單若遺漏或被竄改，結論不成立（後者在威脅模型外）。")
r("`new_imsi = 場域聯集 − known_population`；`candidate_cells = {j : reported(j) ∩ new_imsi ≠ ∅}`。灌水可鎖定嫌疑 cell；虛減無法反查（須 H_i 佐證）。", "多報：`extra = U \\ R`，`candidate_cells = {j : reported(j) ∩ extra ≠ ∅}`，可直接鎖定。少報：v1 無法反查；v2.1 以可信換手事件與初始歸屬定位，定位不到則 hold（4.4.0（二之二））。")
# 名單敘述之其他處
r("### 4.3.3 場域基數必含 LTE 錨點", "### 4.3.3 C_i 以 LTE 錨點名單為參照")
i = x.index("### 4.3.3 C_i 以"); j = x.index("\n---", i)
x = x[:i] + f"### 4.3.3 C_i 以 LTE 錨點名單為參照\n\nC_i 比較 mmWave 名單聯集與 LTE 錨點（CellId=1）名單。只看 mmWave 而沒有參照時，正常之 mmWave 中斷或換手過渡會造成名單浮動而誤判；以錨點為參照後，D-50PH 8 個開發 seed 之 {wins:,} 窗乾淨資料兩名單全部一致（反例 {ci_bad}）。D-S12【待定】。\n" + x[j:]
r("**注入不偏袒偵測器之證據**：E3 守恆式替換**刻意構造為 C_i 無法偵測**（N_total 不變）。", "**注入不偏袒偵測器之證據**：E3 守恆式替換**刻意構造為只比人數之 C_i 無法偵測**（人數不變；改比名單後可偵測，4.6.4）。")
r("C_i：N_total 淨增 |", "C_i：名單多出未登記成員 |"); r("C_i：N_total 淨減（條件見 3.3.4） |", "C_i：名單少於錨點（條件見 3.3.4） |")
assert x.count("| N_total = N_known | 近確定性斷言 |") == 2
x = x.replace("| N_total = N_known | 近確定性斷言 |", "| mmWave 名單聯集 = 錨點名單 | 近確定性斷言 |")
# ---------------------------------------------------------------- 4.7.4
S = lambda k, m: A[k][m]
cl_s, cl_t = S("Si_drift_up_1", "spatial_common_clean"), S("Si_drift_up_1", "temporal_common_clean")
r("| **乾淨序列 FPR（注入區間）** | 【待定】 | 【待定】 | — |", f"| **乾淨序列 FPR（注入區間）** | {f3(cl_s['mean'])}（{rng(cl_s)}） | {f3(cl_t['mean'])}（{rng(cl_t)}） | — |")
for lab, key in (("0.1", "0.1"), ("0.2", "0.2"), ("0.5", "0.5"), ("1.0", "1"), ("2.0", "2"), ("4.0", "4"), ("8.0", "8"), ("15.0", "15")):
    k = f"Si_drift_up_{key}"; a, b = S(k, "spatial_common_lift"), S(k, "temporal_common_lift")
    r(f"| {lab} | 【待定】 | 【待定】 | 【待定】 |", f"| {lab} | {sg(a['mean'])}（{rng(a).replace('-', '−')}） | {sg(b['mean'])}（{rng(b).replace('-', '−')}） | {sg(a['mean'] - b['mean'])} |")
r("**結果**（共同集合；(seed, cell) 樣本之等權平均；差值以未捨入之值計算）：\n\n| 漂移速率（%/秒） | 空間共識參照 | 時間自我參照 | 差值 |", "**結果**（D-50PH 開發 seed、cell 值為 UE 中位數；共同集合；(seed, cell) 樣本之等權平均、括號為 seed 間範圍。**表中為 lift**＝攻擊段告警率 − 同序列乾淨段告警率，不是偵測率；差值由四位小數之摘要計算。漂移向上）：\n\n| 漂移速率（%/秒） | 空間共識參照 | 時間自我參照 | 差值 |")
r("另報：乾淨誤報率之 seed 間範圍；空間參照於全部 full-consensus 後半段窗（原始評估集合）之乾淨誤報率；xApp 全序列之 S_i 違反筆數（口徑不同，不與上表直接對照）【待定】。",
  f"另報：xApp 全序列之 S_i 違反筆數為 {rules['R2_SI_ALONE']:,}／{n_ann:,}（含全部 (節點, 窗)，口徑不同，不與上表直接對照）。共同集合之時間參照於前 10 秒內有上報之窗不足時不可評估之比例【待定】。")
dn = S("Si_drift_down_1", "spatial_common_lift")
r("**核心發現**：【待定】。判讀規則", f"**核心發現**（開發 seed、目前設定 τ_S = 4）：向上漂移越快，空間參照之 lift 越高（2 %/秒 {sg(S('Si_drift_up_2','spatial_common_lift')['mean'])}，15 %/秒 {sg(S('Si_drift_up_15','spatial_common_lift')['mean'])}）；時間參照在所有速率之 lift 都接近 0（15 %/秒 {sg(S('Si_drift_up_15','temporal_common_lift')['mean'])}）。**向下漂移 1 %/秒，空間參照 lift 為 {sg(dn['mean'])}（比乾淨更少告警）**：調低方向在目前設定下抓不到（4.7.3、4.7.5）。判讀規則")
# ---------------------------------------------------------------- 4.7.5 E9
for lab, key in (("1.2", "1.2"), ("1.3", "1.3"), ("1.4", "1.4"), ("1.5", "1.5")):
    k = f"Si_step_x{key}"; a, b = S(k, "spatial_common_lift"), S(k, "temporal_common_lift")
    r(f"| 階躍 | AF = {lab} | 【待定】 | 【待定】 | 【待定】 | 【待定】 | 【待定】 |",
      f"| 階躍 | AF = {lab} | {sg(a['mean'])}（{rng(a)}） | {sg(b['mean'])}（{rng(b)}） | {sg(a['mean'] - b['mean'])} | {f3(S(k,'spatial_common_onset')['mean'])} | {f3(S(k,'temporal_common_onset')['mean'])} |")
extra = "".join(f"| 階躍（調低） | AF = {v} | {sg(S('Si_step_x'+v,'spatial_common_lift')['mean'])}（{rng(S('Si_step_x'+v,'spatial_common_lift')).replace('-', '−')}） | {sg(S('Si_step_x'+v,'temporal_common_lift')['mean'])}（{rng(S('Si_step_x'+v,'temporal_common_lift')).replace('-', '−')}） | {sg(S('Si_step_x'+v,'spatial_common_lift')['mean']-S('Si_step_x'+v,'temporal_common_lift')['mean'])} | {f3(S('Si_step_x'+v,'spatial_common_onset')['mean'])} | {f3(S('Si_step_x'+v,'temporal_common_onset')['mean'])} |\n" for v in ("0.9", "0.8", "0.6"))
r("| 漂移 | 0.1 – 15 %/秒 | 同 4.7.4 | 同 4.7.4 | 同 4.7.4 | — | — |", extra + "| 漂移 | 0.1 – 15 %/秒 | 同 4.7.4 | 同 4.7.4 | 同 4.7.4 | — | — |")
r("**結果**（D-50PH，LOSO，共同集合；偵測率為樣本之等權平均，括號內為 seed 間範圍）：", "**結果**（D-50PH 開發 seed，LOSO，共同集合；**數值為 lift**〔攻擊段告警率 − 乾淨段告警率〕之樣本等權平均，括號內為 seed 間範圍；onset 命中率未扣乾淨值）：")
on_s = [S(f"Si_step_x{v}", "spatial_common_onset")["mean"] for v in ("1.2", "1.5", "0.6")]
x = x.replace("**發現與意涵**：【待定】。此結論限於**以滾動中位數為參照之時間偵測器**", f"**發現與意涵**（目前設定下之負面結果）：調高 ×1.2–×1.5 之空間參照 lift 為 {sg(S('Si_step_x1.2','spatial_common_lift')['mean'])}～{sg(S('Si_step_x1.5','spatial_common_lift')['mean'])}，**小**；調低 ×0.9–×0.6 之 lift 為負（{sg(S('Si_step_x0.9','spatial_common_lift')['mean'])}～{sg(S('Si_step_x0.6','spatial_common_lift')['mean'])}），亦即把延遲調低時告警反而更少。onset 命中率（×1.2：{f3(on_s[0])}）未扣除乾淨序列之對應值，不可單獨當成偵測。此結論限於**以滾動中位數為參照之時間偵測器**", 1)
# ---------------------------------------------------------------- 4.7.5.5 C3
R3, names = C3["results"], {"M1 範圍檢查": "M1_range", "M2 時間自我參照": "M2_selfref", "M3 peer 線性雙側": "M3_peer_lin", "M4 peer 對數雙側": "M4_peer_log2", "M5 peer 對數單側（下）": "M5_peer_log_low", "M6 peer CUSUM 下": "M6_cusum_low", "M6 peer CUSUM 上": "M6_cusum_up", "M7 前作類 LSTM（只學放大）": "M7_prior_lstm", "M8 已知攻擊之監督式 LSTM": "M8_sup_lstm"}
def c3row(m):
    P_ = PR["methods"][m]; q = lambda a: f"{sg(P_[a]['lift'])}"
    return f"{f3(R3[m]['clean_fpr']['mean'])}（{f3(R3[m]['clean_fpr']['seed_min'])}–{f3(R3[m]['clean_fpr']['seed_max'])}） | {f3(R3[m]['clean_any']['mean'])} | {q('step_x1.2')} | {q('step_x1.5')} | {q('step_x0.9')} | {q('step_x0.8')} | {q('step_x0.6')} | {q('driftDown_0.01')}"
comp = C3["comparable"]
for lab, m in names.items():
    mk = lab if comp[m] else lab + "＊"
    r(f"| {lab} | 【待定】 | 【待定】 | 【待定】 | 【待定】 | 【待定】 | 【待定】 | 【待定】 | 【待定】 |", f"| {mk} | {c3row(m)} |")
r(f"| M1 範圍檢查＊ |", f"| M0 原始 S_i（τ_S = 4，未校準）＊ | {c3row('M0_Si_original')} |\n| M1 範圍檢查＊ |")
fit = [v["fit"] for v in C3["folds"].values()]
assert C3["checks"]["C3-2_fit_gate"] == {"M7": True, "M8": True}
r("（LSTM 訓練 balanced accuracy ≥ 0.80）【待定】。", "（LSTM 訓練 balanced accuracy ≥ 0.80）：8 個 fold 全部通過。")
pa = PR["pairs"]; ln = lambda a, b: pa[f"{a} − {b}"]
def pr(a, b, atk):
    v = pa[f"{a} − {b} | {atk}"]; return f"{sg(v['mean'])}（seed 範圍 {sg(v['seed_range'][0])}～{sg(v['seed_range'][1])}，{v['seeds_positive']}／8 為正）"
r("比較九種方法。", "比較十種方法（M0–M8，其中 M6 上下各一）。")
r("**發現**：【待定】。\n\n**比較之性質**", f"""**發現**（8 個開發 seed；＊ 表示乾淨誤報落在 [0.5 %, 2 %] 以外，依事先寫定之規則**不排名**；表中為 lift）：

- **學過這些攻擊之監督式模型在調低方向最強**：×0.6 時，M8 比 M3 高 {pr('M8_sup_lstm', 'M3_peer_lin', 'step_x0.6')}；M8 比 M5（單側）高 {pr('M8_sup_lstm', 'M5_peer_log_low', 'step_x0.6')}。
- **調高方向由只學放大之 M7 領先**：×1.5 時，M7 比 M3 高 {pr('M7_prior_lstm', 'M3_peer_lin', 'step_x1.5')}。
- **原始 S_i（M0）**乾淨誤報 {f3(R3['M0_Si_original']['clean_fpr']['mean'])}，在區間外，只列數字；其調低方向之 lift 為負。
- **不主張 peer 檢查優於監督式方法**。可主張者只有不需要攻擊樣本、不需要事先知道攻擊方向；但單側或雙側檢查的偵測力在這裡都低於學過攻擊者。
- M8 屬「攻擊型態已知」之對照，**不是上限**（其 ×1.2 之 lift 為 {sg(PR['methods']['M8_sup_lstm']['step_x1.2']['lift'])}）。

**比較之性質**""")
# ---------------------------------------------------------------- 4.8.4 D2
mv = sum(v["d2"]["moved"] for v in FU.values()); vio = sum(v["d2"]["violated"] for v in FU.values())
same = sum(v["d2_same_window"]["violated"] for v in FU.values()); pend = sum(v["d2"]["pending_windows"] for v in FU.values())
pn = {k: sum(v[k] for v in D2L.values()) for k in ("decision_diff", "pending_windows_now", "pending_windows_short")}
t = D2I["total"]
r("合法換手是否全部有對應事件、乾淨資料上之誤觸數與其成因（事件遺失、時間未對齊、名單時點）【待定】。", f"8 個開發 seed 共 {mv:,} 次 serving 改變；主設定（前後各一窗）下誤觸 {vio}，只認同窗之敏感度設定為 {same} 個（窗數）。需等一窗才能定案之窗 {pend}（佔 {wins:,} 窗之 {pc(pend / wins, 2)}），全部定案為正常。此與兩種 D2 讀法之乾淨判定比較：決策差異 {pn['decision_diff']}，需等待之窗 {pn['pending_windows_now']}（現行）與 {pn['pending_windows_short']}（另一讀法）。")
i = x.index("**乾淨基線**：D-50PH 開啟合法換手，故 D2"); j = x.index("\n", i)
assert "【待定】" not in x[i:j], "4.8.4 仍有待定"
nb = D2I["by_nearby_events"]
r("其偵測屬**設計必然（by construction）**。", f"其偵測屬**設計必然（by construction）**。D-50PH：主設定偵測 {t['main_det']:,}／{t['main_n']:,}（{pc(t['main_tpr'])}），只認同窗者 {t['main_same_det']:,}／{t['main_n']:,}（{pc(t['main_same_tpr'])}）；漏失隨附近換手事件數增加：附近無事件 {pc(nb['0']['tpr'])}、1–2 個 {pc(nb['1-2']['tpr'])}、3–5 個 {pc(nb['3-5']['tpr'])}、6 個以上 {pc(nb['6+']['tpr'])}（單一 UE 瞬移，規則層；非單一節點攻擊之偵測率）。")
# ---------------------------------------------------------------- 4.9.6.4 乾淨決策（融合 v1）
lt = sum(v["decisions"].get("low-trust", 0) for v in FU.values()); tr = sum(v["decisions"].get("trusted", 0) for v in FU.values())
sv = {"normal": 0, "violated": 0, "unavailable": 0}
for s in ANN.values():
    for a in s: sv[a["S_i"]] += 1
ps = [v["decisions"]["trusted"] / v["n_annotations"] for v in FU.values()]
r("（normal／violated／unavailable；不受融合順序遮蔽；逐節點評估）【待定：D-50PH、D-S12】。", f"（normal／violated／unavailable；不受融合順序遮蔽；逐節點評估）：D-50PH 為 {sv['normal']:,}／{sv['violated']:,}／{sv['unavailable']:,}（共 {n_ann:,} 筆）。**乾淨決策分布（融合 v1）**：trusted {tr:,}（{pc(tr / n_ann)}；seed 間 {pc(min(ps))}–{pc(max(ps))}）、low-trust {lt:,}（{pc(lt / n_ann)}，全部為 `R2_SI_ALONE`）、abstain 0、rejected 0；v2.1 之乾淨准入集合與 v2 相同（檢查 K-clean，4.4.0（三之二））。D-S12【待定】。")
# ---------------------------------------------------------------- 4.4.0（三之二）：v2.1 結果
# ---------------------------------------------------------------- 4.4.0（三之二）、版本頭、5.8
h = []
def row(lab, key2, key3):
    a, b = V21[key2], V21[key3]
    assert a["oth_base"] == b["oth_base"]
    h.append(f"| {lab} | {pc(a['oth_lost_frac'])} | {pc(b['oth_lost_frac'])} |")
for n in (1, 2, 3, 4): row(f"刪 {n} 人，只知自己歷史（主）", f"persist|{n}|full|causal_own|v2", f"persist|{n}|full|causal_own|v21|dA0")
row("刪 1 人，固定腳本", "persist|1|full|fixed|v2", "persist|1|full|fixed|v21|dA0")
row("刪 1 人，較強資訊（全場歷史）", "persist|1|full|causal|v2", "persist|1|full|causal|v21|dA0")
w2, w3 = V21["persist|1|full|causal_own|v2"], V21["persist|1|full|causal_own|v21|dA0"]
r("#### （四）狀態轉移與恢復條件\n", f"""#### （三之二）v2.1 之附帶損失（開發比較）

**量的是**：攻擊者持續從自己名單刪人時，**其他節點**原本會准入的資料，有多少比例因此不能用。受測節點本身一律不准入。輸出 `data/results/phase2/d50ph_v21_compare/`；開發 seed 4200–4207；分母 v2 與 v2.1 相同。

| 攻擊 | v2 | v2.1 |
|---|---:|---:|
""" + "\n".join(h) + f"""

- 對照：v1 下他節點幾乎全部停用（4.6.8）。多報（灌水）的嫌疑節點可直接定位，v2／v2.1 對其他節點沒有損失。
- 六個其他節點全部不能用之注入窗（刪 1 人、只知自己歷史）：{pc(w2['inj_all_others_unadmitted'] / w2['inj_windows'])} → {pc(w3['inj_all_others_unadmitted'] / w3['inj_windows'], 2)}。
- **剩下的損失仍在**：v2.1 不是零，主要來自 hold 逾時。只能寫「降低」，不能寫「解決」。
- 乾淨資料上 v2.1 之准入集合與 v2 相同（K-clean）。
- 限制見（二之二）；未在新 seed 上確認。

#### （四）狀態轉移與恢復條件
""")
r("**未改任何判定規則與門檻**；全部結果待重跑，標【待定】。第六章（`chapter6_v12_3.md`）尚未依本版改寫。", "**12-03 更新**：融合改以 v2.1 為主版本（4.4.0（二之二））、C_i 改為比名單之主版本敘述、4.6–4.9 之部分 D-50PH 結果已填（開發 seed，輸出檔見各節）；門檻未改。其餘標【待定】。第六章（`chapter6_v12_3.md`）尚未依本版改寫。")
r("| 規則版基準線 F | 待第四章於 D-50PH 重跑後凍結（新 git tag【待定】） |", "| 規則版基準線 D0 | 融合 v2.1、Δ_A = 0（2026-11-29 凍結） |")
r("| 授權層 | 邏輯已實作並通過單元測試；未接入 |\n| 訓練與結果 | 【待定】 |", "| 授權層 | 邏輯已實作並通過單元測試；未接入 |\n| PSRO 第二階段（L／R／D0，6 輪） | 檢查全部通過；2026-12-03 啟動正式訓練，執行中；最後評估未開始 |\n| 訓練與結果 | 開發資料之 E31–E34 見 5.8a、4.12.7a；第二階段【待定】 |")
r("**PSRO 啟動前必過**：", "**PSRO 啟動前必過**（2026-11-29 前之要求，皆已完成）：")
open(F, "w", encoding="utf-8").write(x); print("written", sum("待定" in l or "待填" in l for l in x.splitlines()))
