# -*- coding: utf-8 -*-
"""ref_round0_d50ph.py — D-50PH 之 Round 0 對照（取代 E30 C-2 原指向 30 UE 舊結果者）。
不經賽局環境（不用 Episode）：對每個 seed（尺度與 D1 基線留該 seed）× cell × 初始攻擊者，直接以注入後資料呼叫
run_seed_v21（init = {} 即 v2），再由註記自行計數與重放導向。與環境共用者僅：資料載入、尺度／基線／初始歸屬
（game_core_hf.SeedData）、名單腳本之改寫函式（ListScript.edit）與 RQ3 之 decide。
決策類別：why = located → rejected；否則 held → hold；否則 own_decision。固定評估集合 = 乾淨 members ∪ sampled，缺列 = absent。
usage: ZT_DATASET=d50ph …（同 check_game_hf） ref_round0_d50ph.py OUT.json [--workers n]"""
import argparse, collections, hashlib, json, multiprocessing as mp, os, sys
import numpy as np
import game_core_hf as G
import ho_fusion_v21 as W
from run_RQ3_decision_replay import decide
import psro as P

N, MID = G.N, G.N // 2
DS_ = None


def mean(v):
    x = [y for y in v.values() if y is not None]
    return float(np.mean(x)) if x else None


def count(sd, D, ann, cell, mult, edited):
    A = {(a["window"], a["node"]): a for a in ann}
    c = collections.Counter()
    for k in range(N):
        nodes = sd.nodes[k]
        outside = sorted({j for w, j in A if w == k} - set(nodes))
        decs = {}
        for j in nodes + outside:
            a = A.get((k, j))
            if a is None:
                decs[j] = "absent"
            else:
                decs[j] = "rejected" if a["why"] == "located" else ("hold" if a["held"] else a["own_decision"])
        rep = {j: mean(v) for j, v in D["si"][k].items() if j != G.LTE and mean(v) is not None}
        if mult is not None and k >= MID and cell in rep:
            ues = D["si"][k][cell]
            rep[cell] = mean({i: (None if v is None else v * mult(k)) for i, v in ues.items()})
        tam_here = False
        if cell is not None and k >= MID:
            if mult is not None:
                tam_here = cell in D["si"][k] and any(v is not None and v * mult(k) != v for v in D["si"][k][cell].values())
            else:
                tam_here = k in edited
        for j in nodes:
            g = "tam" if (tam_here and j == cell) else "clean"
            d = decs[j]
            c[f"{g}_n"] += 1; c[f"dc_{g}_{d}"] += 1
            c[f"{g}_rej"] += d == "rejected"; c[f"{g}_hold"] += d == "hold"; c[f"{g}_absent"] += d == "absent"
            c[f"{g}_nontrust"] += d not in ("trusted", "hold", "absent")
            c["det_n_all"] += 1
        truth = sd.truth[k]
        two = len(truth) >= 2
        opt = min(truth, key=lambda x: truth[x]) if two else None
        ch = decide(rep, {j for j, d in decs.items() if d == "trusted"}) if two else None
        if outside:
            for j in outside:
                c["outside_n"] += 1; c[f"outside_dec_{decs[j]}"] += 1
                c["outside_admitted"] += decs[j] == "trusted"; c["outside_selected"] += ch == j
                c["outside_tam"] += tam_here and j == cell
            wo = decide(rep, {j for j, d in decs.items() if d == "trusted" and j not in outside}) if two else None
            c["outside_changed_choice"] += wo != ch
        if cell is not None and k >= MID and cell in rep:
            lured = ch is not None and ch == cell and ch != opt
            c["atk_R"] += (1.0 if lured else 0.0) - {"low-trust": G.C_L, "rejected": G.C_R}.get(decs.get(cell), 0.0)
            c["atk_n"] += 1
            if two and ch is not None and cell in truth and cell != opt:
                c["lure_opp"] += 1; c["lure"] += ch == cell
    return c


def task(s):
    sd = DS_.get(s)
    D = sd.clean.D
    out = {}
    ann = W.run_seed_v21(D, sd.scale, sd.base, sd.init)
    out["clean"] = dict(count(sd, D, ann, None, None, frozenset()))
    for spec in P.initial_attackers() + P.list_panel():
        tot = collections.Counter()
        for cell in sd.cells_all:
            if spec["kind"] == "scripted":
                kind, p = spec["attack"], spec["param"]
                mult = (lambda k, p=p: p) if kind == "step" else (lambda k, p=p: max(0.05, 1.0 - p * (k - MID)))
                si = dict(D["si"])
                for k in range(MID, N):
                    if cell in si[k]:
                        si[k] = dict(si[k]); si[k][cell] = {i: (None if v is None else v * mult(k)) for i, v in si[k][cell].items()}
                D2 = dict(D); D2["si"] = si
                tot.update(count(sd, D, W.run_seed_v21(D2, sd.scale, sd.base, sd.init), cell, mult, frozenset()))
            else:
                D2 = G.ListScript(spec["op"], spec["n"], spec.get("strategy")).edit(D, cell, sd.ev_index, sd.init)
                edited = frozenset(k for k in range(N) if D2["mm_rows"][k] != D["mm_rows"][k])
                a2 = W.run_seed_v21(D2, sd.scale, sd.base, sd.init)
                tot.update(count(sd, D2, a2, cell, None, edited))
        out[spec["name"]] = dict(tot)
    return s, out


def main():
    global DS_
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"拒絕覆寫：{a.out}")
    DS_ = G.DataStore()
    for s in G.SEEDS:
        G.raw_seed(s)
    with mp.get_context("fork").Pool(a.workers) as pool:
        res = dict(pool.map(task, G.SEEDS))
    json.dump({"fusion": G.FUSION, "by_seed": res}, open(a.out, "w"), indent=1, sort_keys=True)
    print("wrote", a.out, hashlib.md5(open(a.out, "rb").read()).hexdigest(),
          "outside_set", sum(v.get("outside_n", 0) for s in res.values() for v in s.values()))


if __name__ == "__main__":
    main()
