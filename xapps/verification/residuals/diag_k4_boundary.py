#!/usr/bin/env python3
"""diag_k4_boundary.py — K4 已知偏離之診斷：已知邊界窗附近之分數與告警（D-50PH，唯讀）。

只用現有定義、凍結門檻（τ_S = 4、MIN_PEER = 2、τ_H = 2／3），不刪窗、不調參數。結果為診斷用，不得引用為正式結果：
尺度與基線只用當下已跑完之 seed（LOSO，暫定）；Q-0／Q-4／P-3 驗收尚未執行。
輸入：<input>/seed<s>/（DlE2RlcStats_{percell,r11eff,exact,r9lastset}.txt、R9_enb_uemap.txt、R9_ue_rrc.txt）
輸出：只寫 <out>/k4_boundary_diag.json
計算：
  S_i  cell 值 = 該 cell 當窗各 UE 有效延遲區間平均之中位數（percell_uemed），判定用 zt_kpm_xapp.verify_si；
       尺度公式同 TrustAnchor（1.4826·MAD，訓練 seed 之 mmWave (cell, UE, 窗) 值）。
  C_i  zt_kpm_xapp.verify_ci_ref（RRC 名單，set 模式）。
  D1   含換手，xApp 之單一歸屬視圖不適用；此處只算 UE 層級：已連線（mmState = 9）且當窗任何 mmWave cell 皆無 Rx
       → 缺席連續計數；基線與 z 公式同 TrustAnchor／d1_ue_levels。不做節點歸屬與融合。
  D2、融合判定：未計（以換手事件判定之 D2 尚未實作，對齊窗亦未定）。
窗 W = 邊界事件所在（結束於 W+1 秒之窗），W+1 = 次一窗。
"""
import os, sys, json, argparse, collections
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--input", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--seeds", default="4200,4201,4202,4203,4204,4205")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
os.environ.update(ZT_DATASET="d50ph", ZT_DELAY_SOURCE="percell_uemed", ZT_RESULTS_DIR=a.out)
import percell_source as PS
import zt_kpm_xapp as X

MW = 299
seeds = a.seeds.split(",")
D = {}
for s in seeds:
    aux = os.path.join(a.input, "seed" + s)
    pc = PS.percell_delta(aux, MW)
    chk = PS.check(aux, MW); x4 = PS.check_eff(aux, MW)
    if not (chk["PASS"] and x4["PASS"]):
        raise SystemExit(f"✗ seed {s} 輸入層檢查未過：{chk} {x4}")
    si = dict(PS.si_windows(aux, max_window=MW, _pc=pc, eff=True))
    sv = PS.serving(aux, MW); ci = PS.ci_lists(aux, MW)
    if sorted(si) != list(range(300)) or sorted(sv) != list(range(300)) or sorted(ci) != list(range(300)):
        raise SystemExit(f"✗ seed {s} 缺窗")
    mmrx = {k: {i for (c, i, l), d in pc[k].items() if c != 1 and d[2] > 0} for k in pc}
    state = {}                                  # k → {imsi: 'mmw' | 'lte' | 'absent'}
    for k in range(300):
        state[k] = {i: ("mmw" if i in mmrx[k] else "lte" if sv[k].get(i, (0, 0))[1] == 9 else "absent") for i in range(1, 51)}
    late = [(int(p[1]) // 10**9 - 1, int(p[2]), int(p[6])) for p in PS._rows(os.path.join(aux, "DlE2RlcStats_r9lastset.txt"))
            if int(p[4]) >= int(p[1])]
    D[s] = dict(si=si, ci=ci, state=state, late=late, checks={**chk, "X4": x4})
    print("loaded", s, flush=True)

def dwell_events(state):
    ev = collections.defaultdict(list)
    for i in range(1, 51):
        run = 0
        for k in range(300):
            st = state[k][i]
            if st == "lte": run += 1
            else:
                if st == "mmw" and run: ev[i].append(run)
                run = 0
    return ev

res = {"meta": {"note": "診斷用，暫定尺度（LOSO 僅用已完成 seed），不得引用", "seeds": seeds, "TAU_S": X.TAU_S,
                "MIN_PEER": X.MIN_PEER, "TAU_H": [X.TAU_H_WARN, X.TAU_H_REJECT]}, "seeds": {}}
for s in seeds:
    train = [t for t in seeds if t != s]
    vals = [v for t in train for k in D[t]["si"] for c, u in D[t]["si"][k].items() if c != X.LTE_CELL for v in u.values()]
    vals = np.array(vals); scale = 1.4826 * (float(np.median(np.abs(vals - np.median(vals)))) + 1e-9)
    dwell = collections.defaultdict(list)
    for t in train:
        for i, v in dwell_events(D[t]["state"]).items(): dwell[i] += v
    class A: pass
    anc = A(); anc.dwell = {}
    for i, d in dwell.items():
        if len(d) >= 8:
            m = np.median(d); mad = np.median(np.abs(np.array(d) - m))
            anc.dwell[i] = (float(m), float(1.4826 * mad if mad > 0 else 1.0))
    wins = {k for k, _, _ in D[s]["late"]}
    if len(wins) != 1: raise SystemExit(f"✗ seed {s} 邊界窗非唯一：{wins}")
    W = wins.pop()
    aff_cells = collections.Counter(c for _, _, c in D[s]["late"]); aff_ues = {i for _, i, _ in D[s]["late"]}
    per = {}; run = collections.defaultdict(int); ci_run = 0
    for k in range(300):
        cells = D[s]["si"][k]
        z = {}; verdict = {}
        for c in range(2, 9):
            if c in cells:
                v, zz, _ = X.verify_si(cells, c, scale)
            else:
                v, zz = "no_samples", None
            verdict[c] = v
            if zz is not None: z[c] = zz
        mm, anchor_set = D[s]["ci"][k]
        civ, ci_run, ciev = X.verify_ci_ref(mm, anchor_set, ci_run, "set")
        for i in range(1, 51):
            run[i] = run[i] + 1 if D[s]["state"][k][i] == "lte" else 0
        lv = X.d1_ue_levels(run, anc)
        per[k] = dict(z=z, n_eval=len(z), n_viol=sum(v == "violated" for v in verdict.values()),
                      viol_cells=sorted(c for c, v in verdict.items() if v == "violated"),
                      max_z=max(z.values()) if z else None, med_z=float(np.median(list(z.values()))) if z else None,
                      ci=civ, d1_strong=sum(l == 2 for l, _ in lv.values()), d1_weak=sum(l == 1 for l, _ in lv.values()),
                      d1_strong_affected=sorted(i for i, (l, _) in lv.items() if l == 2 and i in aff_ues))
    others = [k for k in range(300) if k not in (W, W + 1)]
    def pct(key, k):           # 該窗之值於其餘窗中之百分位（≤ 者之比例）
        v = per[k][key]; o = [per[j][key] for j in others if per[j][key] is not None]
        return None if v is None else round(float(np.mean([x <= v for x in o])), 3)
    rate = lambda ks: (sum(per[k]["n_viol"] for k in ks), sum(per[k]["n_eval"] for k in ks))
    res["seeds"][s] = {
        "W": W, "scale_ms_provisional": round(scale, 4), "n_affected_rows": len(D[s]["late"]),
        "affected_cells": dict(sorted(aff_cells.items())), "d1_baseline_ues": len(anc.dwell),
        "windows": {str(k): {**per[k], "pct_max_z": pct("max_z", k), "pct_med_z": pct("med_z", k),
                             "pct_n_viol": pct("n_viol", k), "pct_d1_strong": pct("d1_strong", k)}
                    for k in range(max(0, W - 3), min(300, W + 5))},
        "si_viol_over_eval": {"W": rate([W]), "W+1": rate([W + 1]), "other_windows": rate(others)},
        "ci_violated_windows": {"total": sum(per[k]["ci"] == "violated" for k in range(300)),
                                "at_W_W1": [per[k]["ci"] for k in (W, W + 1)]},
        "d1_strong_mean": {"W": per[W]["d1_strong"], "W+1": per[W + 1]["d1_strong"],
                           "other_windows": round(float(np.mean([per[k]["d1_strong"] for k in others])), 2)},
        "input_checks": D[s]["checks"],
    }
json.dump(res, open(os.path.join(a.out, "k4_boundary_diag.json"), "w"), indent=1, ensure_ascii=False)

print(f"\n{'seed':<6}{'W':>4}{'scale':>8} | S_i violated/evaluated: {'W':>6}{'W+1':>7}{'others':>16} | pct max_z W,W+1 | pct n_viol W,W+1 | C_i W,W+1 | D1 strong W,W+1,others")
for s in seeds:
    r = res["seeds"][s]; W = r["W"]; q = r["si_viol_over_eval"]; w0, w1 = r["windows"][str(W)], r["windows"][str(W + 1)]
    o = q["other_windows"]
    print(f"{s:<6}{W:>4}{r['scale_ms_provisional']:>8} | {q['W'][0]}/{q['W'][1]}  {q['W+1'][0]}/{q['W+1'][1]}  {o[0]}/{o[1]}={o[0]/o[1]:.3f}"
          f" | {w0['pct_max_z']},{w1['pct_max_z']} | {w0['pct_n_viol']},{w1['pct_n_viol']} | {r['ci_violated_windows']['at_W_W1']} (total {r['ci_violated_windows']['total']})"
          f" | {r['d1_strong_mean']['W']},{r['d1_strong_mean']['W+1']},{r['d1_strong_mean']['other_windows']}")
print("\nper-window n_viol (W-3..W+4):")
for s in seeds:
    r = res["seeds"][s]
    print(s, " ".join(f"{k}:{v['n_viol']}/{v['n_eval']}" for k, v in r["windows"].items()))
