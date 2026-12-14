#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_RQ3_chain_counts.py — E36：「攻擊報告被標記 → 失去准入 → 導向改變」之逐窗計數（RQ3 v3 之補充；2026-12-09，寫定於計算前）。
外部審稿：RQ3 中 D0 幾乎未降低誘導，與 S_i 對調低反應弱一致；若要寫成因果，須補同一批窗之計數。
範圍：融合 v2.1（D0）、當秒決策；比較 C_none 與 C_strict；4 種延遲壓低攻擊；開發 seed；逐一以各 mmWave 節點為攻擊者。
窗：評估區間、真值候選 ≥ 2、攻擊者 cell 在真值內且非最佳（誘導機會窗；與 v3 同）。
逐窗記錄：C_none 是否被誘導；攻擊者於受攻擊資料之判定（trusted／low-trust／hold／rejected／abstain／證據閘／當秒未發布／無註記）；
          C_strict 是否准入攻擊者、是否有決策、是否被誘導；同一節點同一窗於乾淨資料之判定（基準標記率）。
檢查 R-8：由本程式之逐窗紀錄重算之 C_none、C_strict（當秒）誘導率，須與 RQ3_d50ph.json 逐 seed 相差 ≤ 1e-12；不符即停。
函式取自 run_RQ3_d50ph（不改）。usage：run_RQ3_chain_counts.py OUT_DIR --v3 RQ3_d50ph.json [--workers n]"""
import argparse, collections, json, multiprocessing as mp, os, sys

import run_RQ3_d50ph as Q
from run_RQ3_d50ph import G, R, N, T0, ATTACKS


def label(a, k):
    if a is None:
        return "no_annotation"
    if a["pub"] > k:
        return "unpublished"
    if a["decision"] == "trusted" and a["evidence_gate"]:
        return "evidence_gate"
    return a["decision"]


def task(seed):
    sd = Q._DS.get(seed)
    D = sd.clean.D
    clean_v = Q.verdicts(sd, D, "v21")
    res = {}
    for name, kind, param in ATTACKS:
        if not kind:
            continue
        c = collections.Counter()
        for cell in sd.cells_all:
            D2 = dict(D)
            w = R.apply_attack([(k, D["si"][k]) for k in range(N)], cell, kind, param, T0)
            D2["si"] = {k: x for k, (_, x) in enumerate(w)}
            vv = Q.verdicts(sd, D2, "v21")
            for k in range(T0, N):
                truth = sd.truth[k]
                if len(truth) < 2:
                    continue
                opt = min(truth, key=lambda x: truth[x])
                if cell not in truth or cell == opt:
                    continue
                cells = D2["si"][k]
                present = {x for x, u in cells.items() if x != G.LTE and u}
                rep = {x: G._mean(v) for x, v in cells.items() if x != G.LTE and G._vals(v)}
                anns = vv.get(k, {})
                a_none = Q.admit("C_none", anns, present, k)
                a_str = Q.admit("C_strict", anns, present, k)
                ch_none, ch_str = R.decide(rep, a_none), R.decide(rep, a_str)
                lab = label(anns.get(cell), k)
                clab = label(clean_v.get(k, {}).get(cell), k)
                c["opp"] += 1
                c[f"atk_label_{lab}"] += 1
                c[f"clean_label_{clab}"] += 1
                c["atk_flagged"] += lab != "trusted"
                c["clean_flagged"] += clab != "trusted"
                c["atk_excluded_strict"] += cell not in a_str
                if ch_none is not None:
                    c["none_decided"] += 1; c["none_lured"] += ch_none == cell
                if ch_str is not None:
                    c["strict_decided"] += 1; c["strict_lured"] += ch_str == cell
                if ch_none == cell:                                         # 鏈：被誘導之窗
                    c[f"chain_label_{lab}"] += 1
                    c["chain_flagged"] += lab != "trusted"
                    c["chain_excluded"] += cell not in a_str
                    c["chain_redirected"] += ch_str is not None and ch_str != cell
                    c["chain_no_decision"] += ch_str is None
                    c["chain_clean_flagged"] += clab != "trusted"
                if ch_str == cell and ch_none != cell:
                    c["strict_only_lured"] += 1
        res[name] = dict(c)
    return seed, res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--v3", required=True); ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit("拒絕覆寫 " + a.out)
    if os.environ.get("ZT_HF_FUSION") != "v21-dA0":
        sys.exit("須 ZT_HF_FUSION=v21-dA0")
    v3 = json.load(open(a.v3))["by_seed"]
    seeds = G.seed_files()
    with mp.Pool(a.workers, initializer=Q.init_worker) as pool:
        res = dict(pool.map(task, seeds, chunksize=1))
    for s in seeds:                                                         # R-8
        for name, x in res[s].items():
            for pol, num, den in (("C_none", "none_lured", "none_decided"), ("C_strict", "strict_lured", "strict_decided")):
                mine = x[num] / x[den] if x.get(den) else None
                ref = v3[s][f"v21|{name}"][f"same_second|{pol}"]["lured"]
                if (mine is None) != (ref is None) or (mine is not None and abs(mine - ref) > 1e-12):
                    sys.exit(f"✗ R-8 seed {s} {name} {pol}: {mine} != {ref}")
    print("R-8 通過：C_none、C_strict 當秒誘導率與 v3 逐 seed 相同", flush=True)
    os.makedirs(a.out)
    tot = {}
    for name in res[seeds[0]]:
        t = collections.Counter()
        for s in seeds:
            t.update(res[s][name])
        tot[name] = dict(t)
    json.dump({"spec": "run_RQ3_chain_counts.py docstring (E36)", "development_seeds": seeds, "fusion": "v21-dA0", "book": "same_second",
               "by_seed": res, "total": tot}, open(os.path.join(a.out, "chain_counts.json"), "w"), indent=1, sort_keys=True)
    print(json.dumps(tot, indent=1, sort_keys=True))
    print("寫入", a.out)


if __name__ == "__main__":
    main()
