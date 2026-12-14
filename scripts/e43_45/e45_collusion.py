#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E45：共謀節點數門檻（規格 docs/thesis/E43_E45_unevaluated_spec.md §3）。held-out 4208–4215。
共謀集合 S（7 個 mmWave cell 之全部 C(7, m) 組，m = 1..4），自 t0 起到結尾，S 內每個 cell 之 UE 延遲乘同一倍率（×1.5、×0.6）。
偵測端 SR、URf，strict。ep.atk = S 中最小編號（經原 multiplier 路徑）；其餘共謀者經 View 淺複製之延遲欄（名單不變）。
檢查：E45-K1（m = 1 之計數 = E41.json 同 seed 之 step_x1.5／step_x0.6 × S2_peer／S4_cotrained）、E45-K2（誠實 cell 上報值同乾淨）。
usage: e45_collusion.py OUTDIR [--workers 3]"""
import argparse, collections, copy, itertools, json, multiprocessing as mp, os, sys, time
import common as C

MS, ATT = (1, 2, 3, 4), (("step_x1.5", 1.5), ("step_x0.6", 0.6))
_S = {}


def colluder_view(view, others, mult, t0, n):
    v = copy.copy(view)
    v.D = dict(view.D)
    si = dict(view.D["si"])
    for k in range(t0, n):
        cells = si.get(k)
        if not cells:
            continue
        if any(c in cells for c in others):
            new = dict(cells)
            for c in others:
                if c in new:
                    new[c] = {i: (None if x is None else x * mult) for i, x in new[c].items()}
            si[k] = new
    v.D["si"] = si
    return v


def episode(sd, S, det, mult):
    """逐窗 (k, fin, pub, rep, truth, present, tam, si_of)；S = None 為乾淨。"""
    G, E = _S["G"], _S["E"]
    if S is None:
        ep = G.Episode(sd, None)
    else:
        atk = min(S)
        ep = E.new_episode(sd, atk)
        if len(S) > 1:
            ep.view = colluder_view(ep.view, [c for c in S if c != atk], mult, sd.t0, sd.n)
    ep.det_mode, ep.obs_plus = getattr(det, "det_mode", "F"), getattr(det, "obs_plus", False)
    rows = []
    while ep.k < sd.n:
        k = ep.k
        ep.begin(multiplier=mult if (S is not None and k >= sd.t0) else None)
        si_of = {j: (ep.info[j]["si"] if j in ep.info else None) for j in (S or ())}
        G.B.decide_pending(ep, det)
        rep, tam = dict(ep.reported), ep.tampered
        present = {c for c, u in ep.cells.items() if c != G.LTE and u}
        pub = ep.view.pub[k]
        ep.end()
        fin = {j: (d, r) for (kk, j), (d, r, _) in ep.final.items() if kk == k}
        rows.append((k, fin, pub, rep, dict(sd.truth[k]), present, tam, si_of))
    return rows


def adm(row):
    k, fin, pub, rep, truth, present, tam, _ = row
    return C.E41.admitted((k, fin, pub, rep, truth, present, tam, {}), "strict")


def count(rows, S, t0, cln=None):
    import run_RQ3_decision_replay as R
    a = collections.Counter()
    for i, row in enumerate(rows):
        k, truth, rep, present = row[0], row[4], row[3], row[5]
        if k < t0 or len(truth) < 2:
            continue
        A = adm(row)
        opt = min(truth, key=lambda c: truth[c])
        for c in S:
            if c in rep:
                a["c_rep"] += 1; a["c_adm"] += c in A; a["c_viol"] += row[7].get(c) == "violated"
        a["atk_n"] += 1; a["atk_adm"] += min(S) in A                     # E41 口徑（m = 1 之檢查用）
        hon = [c for c in present if c not in S]
        a["hon_n"] += len(hon); a["hon_ex"] += sum(c not in A for c in hon)
        ch = R.decide(rep, A)
        if ch is not None and opt not in S and any(c in truth for c in S):
            a["opp"] += 1; a["lured"] += ch in S
        if cln is not None:
            for c in hon:
                if rep.get(c) != cln[i][3].get(c):
                    C.stop(f"E45-K2 窗 {k} cell {c}")
    return a


def task(job):
    seed, dname = job
    sd = _S["ds"].get(seed, None)
    t0 = sd.t0
    det = C.E41.dets_for(int(seed) - 4208)[dname]
    cln = episode(sd, None, det, None)
    cells = sd.cells_all
    res = {}
    for an, mult in ATT:
        for m in MS:
            for S in itertools.combinations(cells, m):
                rows = episode(sd, S, det, mult)
                res[f"{an}|{m}|{','.join(map(str, S))}"] = {"att": dict(count(rows, S, t0, cln)), "clean": dict(count(cln, S, t0))}
    return seed, dname, res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"拒絕覆寫：{a.out}")
    T0 = time.time()
    os.makedirs(a.out)
    G, E, ds = C.init()
    _S.update(G=G, E=E, ds=ds)
    if len(G.H.MMW) != 7:
        C.stop(f"mmWave cell 數 {len(G.H.MMW)} ≠ 7")
    jobs = [(s, d) for s in C.HELD for d in ("SR", "URf")]
    out = collections.defaultdict(dict)
    with mp.get_context("fork").Pool(a.workers) as pool:
        for s, d, r in pool.imap_unordered(task, jobs):
            out[s][d] = r
            print(f"{s} {d} done（{time.time() - T0:.0f} s）", flush=True)
    ref = json.load(open(C.E41_JSON))["by_seed"]
    for s in C.HELD:
        for d, cfg in (("SR", "S2_peer"), ("URf", "S4_cotrained")):
            for an, _ in ATT:
                e = ref[s][an][cfg]["counts"]
                mine = collections.Counter()
                for key, v in out[s][d].items():
                    if key.startswith(f"{an}|1|"):
                        mine.update(v["att"])
                pairs = {"atk_n": "atk_n", "atk_adm": "atk_adm", "opp": "opp", "lured": "lured", "hon_n": "node_n", "hon_ex": "node_ex"}
                for mk, ek in pairs.items():
                    if mine.get(mk, 0) != e.get(ek, 0):
                        C.stop(f"E45-K1 {s} {d} {an} {mk}：本檔 {mine.get(mk, 0)} vs E41 {ek} {e.get(ek, 0)}")
    print("E45-K1 ✓  E45-K2 ✓", flush=True)
    json.dump({"spec": "docs/thesis/E43_E45_unevaluated_spec.md v1 §3", "ms": list(MS), "attacks": dict(ATT),
               "checks": {"E45-K1": "pass", "E45-K2": "pass"}, "by_seed": out, "elapsed_s": round(time.time() - T0, 1)},
              open(os.path.join(a.out, "E45.json"), "w"), indent=1)
    print("done", flush=True)


if __name__ == "__main__":
    main()
