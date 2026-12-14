#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_RQ3_d50ph_common.py — RQ3_D50PH_spec.md §13：同一批窗（8 種政策×算法組合皆有決策）之誘導、誤選、regret。
函式取自 run_RQ3_d50ph（不改）。環境變數同 run_RQ3_d50ph。
usage: run_RQ3_d50ph_common.py OUT_DIR --v3 RQ3_d50ph.json [--workers n]"""
import argparse, collections, json, multiprocessing as mp, os, statistics, sys

import numpy as np
import run_RQ3_d50ph as Q
from run_RQ3_d50ph import G, R, N, T0, VERSIONS, BOOKS, POLICIES, ATTACKS

COMBOS = [(b, p) for b in BOOKS for p in POLICIES]


def rows_of(sd, D_rep, anns_by, atk):
    out = []
    for k in range(T0, N):
        truth = sd.truth[k]
        if len(truth) < 2:
            continue
        opt = min(truth, key=lambda c: truth[c])
        cells = D_rep["si"][k]
        present = {c for c, u in cells.items() if c != G.LTE and u}
        rep = {c: G._mean(v) for c, v in cells.items() if c != G.LTE and G._vals(v)}
        anns = anns_by.get(k, {})
        ch = {(b, p): R.decide(rep, Q.admit(p, anns, present, k if b == "same_second" else None)) for b, p in COMBOS}
        out.append((ch, opt, truth, atk is not None and atk in truth and atk != opt, atk))
    return out


def score(rows, combo, common):
    a = collections.Counter()
    for ch, opt, truth, opp, atk in rows:
        if common and any(v is None for v in ch.values()):
            continue
        c = ch[combo]
        if c is None:
            continue
        a["decided"] += 1
        g = truth.get(c, np.nan) - truth[opt]
        if not np.isnan(g):
            a["rs"] += g; a["rn"] += 1
        a["wrong"] += c != opt
        if opp:
            a["opp"] += 1; a["lured"] += c == atk
    r = lambda x, y: a[x] / a[y] if a[y] else None
    return {"decided": a["decided"], "lured": r("lured", "opp"), "wrong": r("wrong", "decided"), "regret_ms": r("rs", "rn"), "lure_opp": a["opp"]}


def task(seed):
    sd = Q._DS.get(seed)
    D = sd.clean.D
    res = {}
    for v in VERSIONS:
        for name, kind, param in ATTACKS:
            rows = []
            for cell in (sd.cells_all if kind else [None]):
                D2 = D
                if kind:
                    D2 = dict(D)
                    w = R.apply_attack([(k, D["si"][k]) for k in range(N)], cell, kind, param, T0)
                    D2["si"] = {k: c for k, (_, c) in enumerate(w)}
                rows += rows_of(sd, D2, Q.verdicts(sd, D2, v), cell)
            n_common = sum(all(x is not None for x in ch.values()) for ch, *_ in rows)
            res[f"{v}|{name}"] = {"rows": len(rows), "common": n_common,
                                  "own": {f"{b}|{p}": score(rows, (b, p), False) for b, p in COMBOS},
                                  "same": {f"{b}|{p}": score(rows, (b, p), True) for b, p in COMBOS}}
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
    for s in seeds:                                            # R-7
        for key, x in res[s].items():
            for col, m in x["own"].items():
                ref = v3[s][key][col]
                for mine, theirs in (("decided", "decided"), ("lured", "lured"), ("wrong", "wrong"), ("regret_ms", "regret_ms")):
                    p, q = m[mine], ref[theirs]
                    if (p is None) != (q is None) or (p is not None and abs(p - q) > 1e-12):
                        sys.exit(f"✗ R-7 seed {s} {key} {col} {mine}: {p} != {q}")
    print("R-7 通過：各組合自身窗之結果與 v3 逐 seed 相同", flush=True)
    os.makedirs(a.out)
    json.dump({"spec": "RQ3_D50PH_spec.md §13", "development_seeds": seeds, "by_seed": res}, open(os.path.join(a.out, "RQ3_common.json"), "w"), indent=1)
    print("寫入", a.out)


if __name__ == "__main__":
    main()
