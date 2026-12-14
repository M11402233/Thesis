#!/usr/bin/env python3
"""run_E35_simple_locate.py — E35：相同可信紀錄下之簡單定位對照（規格 docs/thesis/E35_simple_locate_spec.md v1）。
開發 seed 4200–4207 only。持續攻擊（150–299 秒），full（同刪延遲樣本），Δ_A = 0。
K-1：重算之 v2.1 持續列（causal_own，n=1–4）須與 d50ph_v21_compare/v21.json 逐項相同。"""
import os, sys, json, argparse, collections, itertools, multiprocessing as mp
import numpy as np
import ho_fusion as H
import ho_fusion_v2 as V
import ho_fusion_v21 as W21
import run_D50PH_attacks as A
import run_D50PH_v2_compare as C
import run_D50PH_v2_worstcase as WC
import run_D50PH_v21_compare as R21
import simple_locate as S

N, MID = A.N, A.MID
NS = (1, 2, 3, 4)
STRATS = ("v21targets", "fixed", "causal_own", "causal")
G = {}


def scope_last(strategy, ev, x, k, ia, j):
    """攻擊者所見之 B-last 怪罪／hold 範圍。causal_own：只用涉及 j 之事件，初始歸屬僅於其為 j 時可知。"""
    E = ev.get(x, [])
    if strategy == "causal_own":
        E = [e for e in E if j in (e[1], e[2])]
        ia = ia if ia == j else None
    return S.attribute_last(E, k, ia)[1]


def choose_last(strategy, ok, n, ev, k, j, init):
    if len(ok) < n:
        return None
    if strategy == "fixed":
        return tuple(ok[:n])
    sc = {x: scope_last(strategy, ev, x, k, init[x][k] if x in init else None, j) - {j} for x in ok}
    best, bs = None, -1
    for combo in itertools.combinations(ok, n):
        s = len(frozenset().union(*[sc[x] for x in combo]))
        if s > bs:
            best, bs = combo, s
            if s == 6:
                break
    return best


def apply_last(D, j, wins, strategy, n, ev, init):
    """同 R21.apply（keep=False），但選擇與 scope 計數依 B-last；v21targets 直接沿用 v2.1 攻擊者之選擇。"""
    E = dict(D); E["mm_rows"] = dict(D["mm_rows"]); E["serv"] = dict(D["serv"]); E["ci"] = dict(D["ci"]); E["si"] = dict(D["si"])
    ok, scopes = [], []
    for k in wins:
        rows = D["mm_rows"][k]
        cand, _ = A.deletable(rows, j)
        if strategy == "v21targets":
            gone = R21.choose("causal_own", cand, n, ev, k, j, init)
        else:
            gone = choose_last(strategy, cand, n, ev, k, j, init)
        if gone is None:
            continue
        g = set(gone)
        r2 = [r for r in rows if not (r[0] == j and r[1] in g)]
        E["mm_rows"][k] = r2
        E["serv"][k], _ = H.serving_window(r2)
        E["ci"][k] = (H.lists_of(r2), D["ci"][k][1])
        E["si"][k] = A.drop_samples(D["si"][k], j, g)
        ok.append(k)
        cur = set()
        for x in g:
            c, cs = S.attribute_last(ev.get(x, []), k, init[x][k] if x in init else None)
            if c is None:
                cur |= cs
        scopes.append(len(cur - {j}))
    return (E if ok else None), ok, scopes


def task(arg):
    s, j = arg
    D, ev, init = G["D"][s], V.index_events(G["D"][s]["events"]), G["init"][s]
    out = collections.defaultdict(collections.Counter)
    for n in NS:
        # K-1：v2.1 重算
        E, ok, sc, _ = R21.apply(D, j, range(MID, N), "causal_own", n, ev, False, init)
        if E is not None:
            WC.record(out[f"persist|{n}|full|causal_own|v21|dA0"],
                      C.amap(W21.run_seed_v21(E, G["scale"][s], G["base"][s], init), "v2"), G["clean_v21"][s], j, ok, sc)
        for st in STRATS:
            E, ok, sc = apply_last(D, j, range(MID, N), st, n, ev, init)
            if E is not None:
                WC.record(out[f"persist|{n}|full|{st}|blast"],
                          C.amap(S.run_seed_last(E, G["scale"][s], G["base"][s], init), "v2"), G["clean_blast"][s], j, ok, sc)
    return s, j, {k: dict(x) for k, x in out.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True); ap.add_argument("--prefix", required=True)
    ap.add_argument("--v21-ref", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=3); ap.add_argument("--cells", default="2,3,4,5,6,7,8")
    ap.add_argument("--test-seeds", default=None); ap.add_argument("--lag", type=int, default=0)
    a = ap.parse_args()
    S.LAG = a.lag                                                    # 規格 §8；fork 之 worker 繼承
    if os.path.exists(a.out):
        sys.exit("拒絕覆寫 " + a.out)
    os.makedirs(a.out)
    os.environ["ZT_DELAY_SOURCE"] = "percell_uemed"; os.environ["ZT_FUSION_ORDER"] = "severity"
    seeds = [str(x) for x in range(4200, 4208)]
    tests = a.test_seeds.split(",") if a.test_seeds else seeds
    assert all(4200 <= int(s) <= 4207 for s in tests), "只用開發 seed"
    D = {s: H.load_seed(os.path.join(a.root, f"D50PH_ues50_t300_seed{s}_aux")) for s in seeds}
    G.update(D=D, scale={}, base={}, init={}, clean_v21={}, clean_blast={})
    cdiff = {}
    for s in tests:
        train = [t for t in seeds if t != s]
        vals = np.array([v for t in train for k in D[t]["si"] for c, u in D[t]["si"][k].items() if c in H.MMW for v in u.values() if v is not None])
        G["scale"][s] = 1.4826 * (float(np.median(np.abs(vals - np.median(vals)))) + 1e-9)
        dw = collections.defaultdict(list)
        for t in train:
            for i, v in H.dwell_from(D[t]).items():
                dw[i] += v
        G["base"][s] = H.d1_baseline(dw)
        anc = W21.parse_anchor(os.path.join(a.prefix, f"seed{s}_on", "R12_anchor_events.txt"))
        lists = {k: D[s]["ci"][k][1] for k in range(N)}
        G["init"][s], _ = W21.init_timeline(anc, D[s]["T"], lists, 0)
        cv = C.amap(W21.run_seed_v21(D[s], G["scale"][s], G["base"][s], G["init"][s]), "v2")
        cb = C.amap(S.run_seed_last(D[s], G["scale"][s], G["base"][s], G["init"][s]), "v2")
        G["clean_v21"][s], G["clean_blast"][s] = cv, cb
        adm_v = {k for k, x in cv.items() if x[0]}; adm_b = {k for k, x in cb.items() if x[0]}
        why = collections.Counter(cb[k][1] for k in adm_v - adm_b if k in cb)
        cdiff[s] = dict(n_v21=len(cv), n_blast=len(cb), admit_v21=len(adm_v), admit_blast=len(adm_b),
                        lost_vs_v21=len(adm_v - adm_b), gained_vs_v21=len(adm_b - adm_v), lost_why=dict(why))
        print("clean", s, json.dumps(cdiff[s]), flush=True)
    json.dump(cdiff, open(os.path.join(a.out, "clean_diff.json"), "w"), indent=1, sort_keys=True)
    ref = json.load(open(os.path.join(a.v21_ref, "v21.json")))["results"]
    cells = [int(x) for x in a.cells.split(",")]
    R = collections.defaultdict(dict)
    with mp.get_context("fork").Pool(a.workers) as pool:
        for s, j, o in pool.imap_unordered(task, [(s, j) for s in tests for j in cells]):
            for n in NS:                                                     # K-1
                key = f"persist|{n}|full|causal_own|v21|dA0"
                mine, theirs = o.get(key), ref[s][str(j)].get(key)
                if (mine is None) != (theirs is None) or (mine and any(mine.get(f, 0) != theirs.get(f, 0) for f in set(mine) | set(theirs))):
                    pool.terminate()
                    sys.exit(f"✗ K-1 {s}/{j}/{key}")
            R[s][j] = o; print(s, j, "done", flush=True)
    json.dump({"spec": "docs/thesis/E35_simple_locate_spec.md v1.1", "lag": S.LAG, "results": R}, open(os.path.join(a.out, "e35.json"), "w"), sort_keys=True)
    T = collections.defaultdict(collections.Counter); P = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    for s in R:
        for j in R[s]:
            for k, v in R[s][j].items():
                T[k].update(v); P[k][s].update(v)
    summ = {}
    for k, v in sorted(T.items()):
        rates = {s: P[k][s]["oth_lost"] / P[k][s]["oth_base"] for s in P[k] if P[k][s]["oth_base"]}
        summ[k] = dict(v, oth_lost_frac=round(v["oth_lost"] / v["oth_base"], 4) if v["oth_base"] else None,
                       per_seed={s: round(r, 4) for s, r in sorted(rates.items())},
                       all_others_frac=round(v["inj_all_others_unadmitted"] / v["inj_windows"], 4) if v["inj_windows"] else None)
    json.dump(summ, open(os.path.join(a.out, "summary.json"), "w"), indent=1, sort_keys=True)
    print("K-1 pass; done", flush=True)


if __name__ == "__main__":
    main()
