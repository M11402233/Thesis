#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E39 L2 加報（事後新增，2026-12-12 使用者決定；規格 §1.7）：X-A|alone-cell ＝ X-A 之 cell 旗標（UE 中位數 > 門檻）→ 該 cell 不准入，
上報值不改（與 X-L／X-R|alone 同語意）。其餘條件同 e39_L2.py。
檢查：E39-K5 本程式之 none 與 SR 之全部計數與 L2.json 逐筆相同。
usage: e39_L2_xacell.py L1DIR L2DIR OUTDIR [--workers n]"""
import argparse, collections, json, multiprocessing as mp, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import e39_L2 as L

_G = L._G


def task(job):
    seed, i = job
    P, M = _G["P"], _G["M"]
    import e34_decision as E34
    import run_RQ3_decision_replay as R
    ds = P._W["ds"]
    sd = ds.get(seed, None)
    E = P._W["E"]
    t0 = sd.t0
    D = sd.clean.D
    res = {}
    for name, spec in L.SCEN:
        acc = collections.defaultdict(collections.Counter)
        for cell in (sd.cells_all if spec else [None]):
            cm = {} if spec is None else {cell: L.mult_fn(spec, t0)}
            xa_cell, _ = M.xa_flags(seed, cm)
            base = L.rows_of(sd, cell, E.FloorDetector(), spec)
            for row in base:
                k, truth, present, rep = row[0], row[4], row[5], row[3]
                if k < t0 or len(truth) < 2:
                    continue
                si = D["si"][k]
                ues = {c: {u: v for u, v in si[c].items() if v is not None} for c in present if c in si}
                others = [c for c in present if c != cell]
                n_rec = sum(len(ues.get(c, {})) for c in others)
                adm = {"none": present, "SR": E34.strict(row),
                       "X-A|alone-cell": {c for c in present if not xa_cell.get((k, c), False)}}
                opt = min(truth, key=lambda c: truth[c])
                for pol, A in adm.items():
                    a = acc[pol]
                    ch = R.decide(rep, A)
                    a["win"] += 1
                    a["node_n"] += len(others); a["node_ex"] += sum(c not in A for c in others)
                    a["rec_n"] += n_rec
                    a["rec_ex"] += sum(len(ues.get(c, {})) for c in others if c not in A)
                    if cell is not None:
                        a["atk_n"] += 1; a["atk_adm"] += cell in A
                    if ch is None:
                        continue
                    a["avail"] += 1
                    g = truth.get(ch, np.nan) - truth[opt]
                    if not np.isnan(g):
                        a["rs"] += g; a["rn"] += 1
                    if cell is not None and cell in truth and cell != opt:
                        a["opp"] += 1; a["lured"] += ch == cell
        r = lambda a, x, y: a[x] / a[y] if a[y] else None
        res[name] = {p: {"lure": r(a, "lured", "opp"), "opp": a["opp"], "regret_ms": r(a, "rs", "rn"), "availability": r(a, "avail", "win"),
                         "other_node_excluded": r(a, "node_ex", "node_n"), "other_record_excluded": r(a, "rec_ex", "rec_n"),
                         "attacker_admitted": r(a, "atk_adm", "atk_n"), "counts": dict(a)} for p, a in acc.items()}
    return seed, res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("l1dir"); ap.add_argument("l2dir"); ap.add_argument("out"); ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--seeds", default="")
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"拒絕覆寫：{a.out}")
    T0 = time.time()
    seeds = a.seeds.split(",") if a.seeds else [str(x) for x in range(4208, 4216)]
    ref = json.load(open(os.path.join(a.l2dir, "L2.json")))["by_seed"]
    L.winit(a.l1dir)
    out = {}
    with mp.get_context("fork").Pool(a.workers) as pool:
        for s, r in pool.imap_unordered(task, [(s, int(s) - 4208) for s in seeds]):
            for sc in r:                                                    # E39-K5
                for pol in ("none", "SR"):
                    # 紀錄層排除之計數：L2 之 none／SR 與本程式同式（未乘攻擊倍數不影響計數）
                    if r[sc][pol]["counts"] != ref[s][sc][pol]["counts"]:
                        sys.exit(f"✗ E39-K5 seed {s} {sc} {pol}：{r[sc][pol]['counts']} ≠ {ref[s][sc][pol]['counts']}")
            out[s] = r
            print(f"seed {s} done, E39-K5 ✓（{time.time() - T0:.0f} s）", flush=True)
    os.makedirs(a.out)
    json.dump({"spec": "E39_E41 §1.7（事後加報）", "seeds": seeds, "checks": {"E39-K5": "pass"}, "by_seed": out,
               "elapsed_s": round(time.time() - T0, 1)}, open(os.path.join(a.out, "L2_xacell.json"), "w"), indent=1)
    print("done", flush=True)


if __name__ == "__main__":
    main()
