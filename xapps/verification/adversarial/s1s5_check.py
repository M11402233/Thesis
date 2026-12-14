# -*- coding: utf-8 -*-
"""S1–S5 窮舉檢查（docs/thesis/S1S5_check_spec.md）。環境同 E32；匯入 psro／env_kpm_game，不改既有檔。
usage: s1s5_check.py OUT [--workers 8]"""
import argparse, json, multiprocessing as mp, os, sys
import numpy as np
import psro as P

SEV = {"trusted": 0, "abstain": 1, "low-trust": 2, "rejected": 3}
SCEN = {"clean": None, "drift": ("drift", 0.01), "step0.6": ("step", 0.6),
        "list_del1_own": ("list", ("del", 1, "causal_own")), "list_del2_fixed": ("list", ("del", 2, "fixed")), "list_fab2": ("list", ("fab", 2, None))}
ONLY = [s for s in os.environ.get("S1S5_SCEN", "").split(",") if s]


def job(args):
    seed, scen = args
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    sd = ds.get(seed, None)
    spec = SCEN[scen]
    nS, nH = len(G.TS_GRID), len(G.TH_GRID)
    grid = [(s, h) for s in range(nS) for h in range(nH)]
    wide = (G.TS_GRID.index(6.0), G.TH_GRID.index(4.0))
    c = {k: 0 for k in ("pairs", "S1_l1", "S1_viol", "S1_action_viol", "S2_unavail", "S2_viol", "S2_action_viol",
                        "S3_pairs", "S3_mono_viol", "S3_wide_viol", "S3_action_n", "S3_action_viol",
                        "hold_n", "hold_th_dep", "located_n", "ci_pending_n", "ci_pending_not_rejected", "S4_n", "S4_viol", "S5_records", "S5_with_threshold")}
    ex = {k: [] for k in ("S1", "S2", "S3_mono", "S3_wide", "S3_action", "S4", "hold")}
    SM = os.environ.get('S1S5_SMOKE')
    for cell in (sd.cells_all[:1] if SM else sd.cells_all):
        atk = None if spec is None else (G.ListScript(*spec[1]) if spec[0] == "list" else G.ScriptedAttack(*spec))
        ep = E.new_episode(sd, cell); ep.det_mode = "TL"
        if spec is not None and spec[0] == "list":
            ep.set_script(atk.list_script)
        while ep.k < (min(sd.n, 25) if SM else sd.n):
            k = ep.k
            ep.begin(multiplier=None if atk is None else atk.multiplier(ep))
            for j in list(ep.info):
                c["pairs"] += 1
                fl = {g: ep.floor_at(j, *g) for g in grid}
                decs = {g: fl[g][0] for g in grid}
                hold = [d == "hold" for d in decs.values()]
                if any(hold):
                    c["hold_n"] += 1
                    if not all(hold):
                        c["hold_th_dep"] += 1
                        if len(ex["hold"]) < 20: ex["hold"].append((seed, scen, cell, k, j))
                    continue
                # S1
                l1 = [(fl[g][1].startswith("R1_") and fl[g][1] != "R1_CI_PENDING") or fl[g][1] == "located" for g in grid]
                c["located_n"] += any(fl[g][1] == "located" for g in grid)
                if any(fl[g][1] == "R1_CI_PENDING" for g in grid):
                    c["ci_pending_n"] += 1; c["ci_pending_not_rejected"] += any(decs[g] != "rejected" for g in grid if fl[g][1] == "R1_CI_PENDING")
                if any(l1):
                    c["S1_l1"] += 1
                    if not (all(l1) and all(decs[g] == "rejected" for g in grid)):
                        c["S1_viol"] += 1
                        if len(ex["S1"]) < 20: ex["S1"].append((seed, scen, cell, k, j))
                # S2
                if any(fl[g][2]["si"] == "unavailable" for g in grid):
                    c["S2_unavail"] += 1
                    bad = [g for g in grid if fl[g][2]["si"] == "unavailable" and decs[g] == "trusted"]
                    if bad:
                        c["S2_viol"] += 1
                        if len(ex["S2"]) < 20: ex["S2"].append((seed, scen, cell, k, j, bad[0]))
                # S3 (a)(b)
                sv = {g: SEV[decs[g]] for g in grid}
                for g1 in grid:
                    for g2 in grid:
                        if g1 != g2 and g1[0] <= g2[0] and g1[1] <= g2[1]:
                            c["S3_pairs"] += 1
                            if sv[g1] < sv[g2]:
                                c["S3_mono_viol"] += 1
                                if len(ex["S3_mono"]) < 20: ex["S3_mono"].append((seed, scen, cell, k, j, g1, g2, decs[g1], decs[g2], fl[g1][1], fl[g2][1]))
                for g in grid:
                    if sv[wide] > sv[g]:
                        c["S3_wide_viol"] += 1
                        if len(ex["S3_wide"]) < 20: ex["S3_wide"].append((seed, scen, cell, k, j, g, decs[wide], decs[g]))
                # 動作層（S1 S2 S3c S4）
                for g in grid:
                    ep.th[j] = g
                    m = ep.mask_th(j)
                    for a in range(27):
                        if not m[a]:
                            continue
                        ep.th[j] = g
                        s0, h0 = g
                        dec = ep.decide_node_th(j, a)
                        n1 = ep.th[j]
                        c["S4_n"] += 1
                        if max(abs(n1[0] - s0), abs(n1[1] - h0)) > 1 or not (0 <= n1[0] < nS and 0 <= n1[1] < nH):
                            c["S4_viol"] += 1
                            if len(ex["S4"]) < 20: ex["S4"].append((seed, scen, cell, k, j, g, a, n1))
                        c["S3_action_n"] += 1
                        if SEV[dec] < sv[wide]:
                            c["S3_action_viol"] += 1
                            if len(ex["S3_action"]) < 20: ex["S3_action"].append((seed, scen, cell, k, j, g, a, dec, decs[wide]))
                        if any(l1) and dec != "rejected":
                            c["S1_action_viol"] += 1
                        if fl[n1][2]["si"] == "unavailable" and dec == "trusted":
                            c["S2_action_viol"] += 1
                        rec = ep.final[(k, j)]
                        c["S5_records"] += 1; c["S5_with_threshold"] += len(rec) > 3 or any(isinstance(x, tuple) for x in rec)
                    ep.th[j] = g
            ep.k += 1
    return seed, scen, c, ex


def constructive():
    """S1、S2 於規則層之完整輸入空間窮舉（zt_kpm_xapp.fuse_detail）；S3 之規則層見資料檢查"""
    import itertools
    X = P._W.get("X") or __import__("game_core_hf").X
    n = {"combos": 0, "S1_cases": 0, "S1_viol": 0, "S2_cases": 0, "S2_viol": 0, "pending_cases": 0, "pending_dec": {}}
    ex = []
    for ci, run, si, d2, d3, d1, bound in itertools.product(("conserved", "violated"), (0, 1, 2, 3), ("normal", "violated", "unavailable"),
                                                           ("normal", "violated"), (None, "normal", "violated"), ("normal", "weak", "strong"), (True, False)):
        ev = {"cells": ["c"]} if bound else {"cells": []}
        dec, rid, _ = X.fuse_detail(ci, run, si, d2, d1, ev, "c", d3)
        n["combos"] += 1
        veto = (ci == "violated" and run >= X.L_C) or d2 == "violated" or d3 == "violated"
        if veto:
            n["S1_cases"] += 1
            if dec != "rejected":
                n["S1_viol"] += 1; ex.append(("S1", ci, run, si, d2, d3, d1, bound, dec, rid))
        elif ci == "violated":
            n["pending_cases"] += 1; n["pending_dec"][dec] = n["pending_dec"].get(dec, 0) + 1
        if si == "unavailable":
            n["S2_cases"] += 1
            if dec == "trusted":
                n["S2_viol"] += 1; ex.append(("S2", ci, run, si, d2, d3, d1, bound, dec, rid))
    n["examples"] = ex[:20]; n["L_C"] = X.L_C
    return n


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(); os.makedirs(a.out)
    jobs = [(str(s), sc) for s in range(4200, 4208) for sc in SCEN if not ONLY or sc in ONLY]
    tot, exs = {}, {}
    cons = constructive()
    print("constructive", cons, flush=True)
    json.dump(cons, open(os.path.join(a.out, "constructive.json"), "w"), indent=1)
    with mp.Pool(a.workers, initializer=P._init_worker) as pool:
        for seed, scen, c, ex in pool.imap_unordered(job, jobs):
            print("done", seed, scen, {k: v for k, v in c.items() if "viol" in k or k == "pairs"}, flush=True)
            for k, v in c.items(): tot[k] = tot.get(k, 0) + v
            for k, v in ex.items(): exs.setdefault(k, []).extend(v[:max(0, 20 - len(exs.get(k, [])))])
    json.dump({"totals": tot, "counterexamples": exs}, open(os.path.join(a.out, "summary.json"), "w"), indent=1, default=str)
    print("DONE", tot)

if __name__ == "__main__":
    main()
