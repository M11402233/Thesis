#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E43 §1a（事後補充，看過 E43 結果後加）：同 E43，另記全部判定之規則代號。
E43：低 UE 密度下之證據可得性（規格 docs/thesis/E43_E45_unevaluated_spec.md §1）。乾淨重放，偵測端 SR，strict。
資料：D-S12 4200–4207（代號 142xx）、D-50PH 開發 4200–4207、held-out 4208–4215。
檢查：E43-K1（held-out 乾淨之其他節點排除計數 = E41.json clean.S2_peer）、E43-K2（peer 獨立重算）、E43-K3（D-S12 每窗 UE ≤ 12）。
usage: e43_availability.py OUTDIR [--workers 3]"""
import argparse, collections, json, multiprocessing as mp, os, sys, time
import common as C

_S = {}


def peers_indep(cells, j, LTE):
    v = {c: [x for x in u.values() if x is not None] for c, u in cells.items() if c != LTE}
    return sum(1 for c in v if c != j and v[c])


def task(seed):
    import run_RQ3_decision_replay as R
    G, E, ds = _S["G"], _S["E"], _S["ds"]
    test = C.S12[seed] if seed in C.S12 else None           # D-S12：同 e33s2_ds12 zero（排除同編號開發 seed）
    sd = ds.get(seed, test)
    det = E.FloorDetector()
    ep = G.Episode(sd, None)
    ep.det_mode = getattr(det, "det_mode", "F")
    c = collections.Counter()
    k1 = collections.Counter()
    ue_max = 0
    while ep.k < sd.n:
        k = ep.k
        ep.begin(multiplier=None)
        info = {j: ep.info.get(j) for j in sd.nodes[k]}
        cells = dict(ep.cells)
        G.B.decide_pending(ep, det)
        rep = dict(ep.reported)
        present = {x for x, u in ep.cells.items() if x != G.LTE and u}
        pub = ep.view.pub[k]
        ep.end()
        fin = {j: (d, r) for (kk, j), (d, r, _) in ep.final.items() if kk == k}
        ue_max = max(ue_max, len({i for x, u in cells.items() for i in u}))
        for j in sd.nodes[k]:
            c["nw"] += 1
            inf = info[j]
            d, r = fin.get(j, ("absent", "absent"))
            c["dec|" + d] += 1
            if d == "abstain":
                c["abst_rid|" + str(r)] += 1
            c["rid|" + d + "|" + str(r)] += 1                # 事後補充（§1a）：全部判定之規則代號
            if inf is None:
                c["si|no_info"] += 1
                continue
            si, peer = inf["si"], inf["peer"]
            c["si|" + si] += 1
            if si == "unavailable":
                own_vals = [x for x in cells.get(j, {}).values() if x is not None]
                c["unavail|" + ("no_own_value" if not own_vals else "peer_lt2")] += 1
            pi = peers_indep(cells, j, G.LTE)
            if peer is None:
                c["peer|none"] += 1
            else:
                if peer != pi:
                    C.stop(f"E43-K2 seed {seed} 窗 {k} 節點 {j}：info {peer} 重算 {pi}")
                c["peer|" + (str(peer) if peer < 3 else "3+")] += 1
        A = C.E41.admitted((k, fin, pub, rep, dict(sd.truth[k]), present, False, {}), "strict")
        c["win"] += 1
        c["steer_win"] += R.decide(rep, A) is not None
        c["adm"] += sum(1 for j in sd.nodes[k] if j in A)
        if k >= sd.t0 and len(sd.truth[k]) >= 2:           # E41 口徑
            k1["node_n"] += len(present); k1["node_ex"] += sum(x not in A for x in present)
    if seed in C.S12 and ue_max > 12:
        C.stop(f"E43-K3 seed {seed}：每窗 UE 最多 {ue_max}")
    return seed, {"counts": dict(c), "k1": dict(k1), "ue_max": ue_max}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"拒絕覆寫：{a.out}")
    T0 = time.time()
    os.makedirs(a.out)
    C.make_anchor(os.path.join(a.out, "anchor"), ds12=True)
    G, E, ds = C.init(ds12=True)
    _S.update(G=G, E=E, ds=ds)
    seeds = list(C.S12) + C.DEV + C.HELD
    out = {}
    with mp.get_context("fork").Pool(a.workers) as pool:
        for s, r in pool.imap_unordered(task, seeds):
            out[s] = r
            print(f"seed {s} done（{time.time() - T0:.0f} s）", flush=True)
    ref = json.load(open(C.E41_JSON))["by_seed"]
    for s in C.HELD:
        e = ref[s]["clean"]["S2_peer"]["counts"]
        mine = out[s]["k1"]
        if (mine["node_n"], mine["node_ex"]) != (e["node_n"], e["node_ex"]):
            C.stop(f"E43-K1 seed {s}：本檔 {mine} vs E41 {e['node_n']}/{e['node_ex']}")
    print("E43-K1 ✓  E43-K2 ✓  E43-K3 ✓", flush=True)
    json.dump({"spec": "docs/thesis/E43_E45_unevaluated_spec.md v1 §1 + §1a (post-hoc rule ids)", "groups": {"DS12": list(C.S12), "D50PH_dev": C.DEV, "D50PH_heldout": C.HELD},
               "checks": {"E43-K1": "pass", "E43-K2": "pass", "E43-K3": "pass"}, "by_seed": out, "elapsed_s": round(time.time() - T0, 1)},
              open(os.path.join(a.out, "E43.json"), "w"), indent=1)
    print("done", flush=True)


if __name__ == "__main__":
    main()
