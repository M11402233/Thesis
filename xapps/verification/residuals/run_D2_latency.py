#!/usr/bin/env python3
"""run_D2_latency.py — D2 兩讀法於單一 UE 瞬移注入下之發布延遲（docs/thesis/D2_latency_spec.md v1）。
usage: run_D2_latency.py AUX_ROOT FUSION_V1_DIR OUT_DIR [--seeds 4200,…] [--workers 4]
只讀 AUX_ROOT 與 FUSION_V1_DIR；只寫 OUT_DIR（已存在即拒絕）。任一檢查失敗即停，不寫結果。"""
import argparse, collections, json, multiprocessing as mp, os, statistics, sys
import ho_fusion as H

N = 300
POL = ("now", "short")
EXPECT = dict(clean_pending=(30, 227), clean_pending_nw=(210, 1589), n=69971, det=(68421, 68429), differ=8)


def one_seed(job):
    seed, root, fdir = job
    D = H.load_seed(os.path.join(root, f"D50PH_ues50_t300_seed{seed}_aux"))
    serv, events = D["serv"], D["events"]
    recs = collections.Counter(x["window"] for x in json.load(open(os.path.join(fdir, f"annotations_{seed}.json"))))
    ue_ev = collections.defaultdict(list)
    for e in events:
        ue_ev[e[1]].append(e)
    ues = sorted({i for k in serv for i in serv[k]})
    base = {i: {k: ({i: serv[k][i]} if i in serv[k] else {}) for k in range(N)} for i in ues}
    clean = {p: {i: H.d2_eval(base[i], ue_ev[i], N, policy=p) for i in ues} for p in POL}
    res = dict(seed=seed, n=0, differ=0)
    cnt, fld = {}, {}
    for p in POL:                                                  # K1
        cnt[p] = [sum(clean[p][i][w]["pending"] for i in ues) for w in range(N)]
        fld[p] = H.d2_eval(serv, events, N, policy=p)
        for w in range(N):
            if (cnt[p][w] > 0) != fld[p][w]["pending"] or \
               any(clean[p][i][w]["verdict"] == "violated" for i in ues) != (fld[p][w]["verdict"] == "violated"):
                raise SystemExit(f"✗ K1 seed {seed} {p} 窗 {w}：逐 UE 聯集 ≠ 全體計算")
        pw = [w for w in range(N) if cnt[p][w]]
        res[p] = dict(clean_pending=len(pw), clean_pending_nw=sum(recs[w] for w in pw), det=0, wait=0,
                      pub=collections.Counter(), new_k=0, new_k1=0, new_other=0, removed=0, new_nw=0,
                      inj_with_new=0)
    pair = collections.Counter()
    for i in ues:
        for k in range(1, N - 1):
            A = serv[k - 1].get(i)
            if A is None or serv[k].get(i) != A or serv[k + 1].get(i) != A:
                continue
            s2 = dict(base[i]); s2[k] = {i: (A % 7) + 2}
            res["n"] += 1
            pub, det = {}, {}
            for p in POL:
                a = H.d2_eval(s2, ue_ev[i], N, policy=p)
                c = clean[p][i]
                changed = [w for w in range(N) if a[w]["pending"] != c[w]["pending"]]
                field = lambda w: cnt[p][w] - c[w]["pending"] + a[w]["pending"] > 0
                new = [w for w in changed if field(w) and not cnt[p][w]]
                gone = [w for w in changed if cnt[p][w] and not field(w)]
                r = res[p]
                r["new_k"] += k in new; r["new_k1"] += (k + 1) in new
                r["new_other"] += sum(w not in (k, k + 1) for w in new); r["removed"] += len(gone)
                r["new_nw"] += sum(recs[w] for w in new); r["inj_with_new"] += bool(new)
                vw = [w for w in (k, k + 1) if a[w]["verdict"] == "violated"]
                det[p] = bool(vw)
                if vw:
                    r["det"] += 1; r["wait"] += field(vw[0])
                    pub[p] = min(w + field(w) for w in vw) - k
                    r["pub"][pub[p]] += 1
            res["differ"] += det["now"] != det["short"]
            if det["now"] and det["short"]:
                pair[f"both_delta_{pub['short'] - pub['now']:+d}"] += 1
            else:
                pair["only_now" if det["now"] else "only_short" if det["short"] else "neither"] += 1
    for p in POL:
        res[p]["pub"] = {str(v): res[p]["pub"][v] for v in sorted(res[p]["pub"])}
    res["pair"] = dict(sorted(pair.items()))
    print(seed, "n", res["n"], {p: (res[p]["det"], res[p]["wait"], res[p]["pub"]) for p in POL}, flush=True)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root"); ap.add_argument("fdir"); ap.add_argument("out")
    ap.add_argument("--seeds", default=",".join(map(str, range(4200, 4208))))
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"拒絕覆寫 {a.out}")
    seeds = [int(s) for s in a.seeds.split(",")]
    with mp.Pool(a.workers) as pool:
        rs = pool.map(one_seed, [(s, a.root, a.fdir) for s in seeds], chunksize=1)
    tot = lambda f: sum(f(r) for r in rs)
    if seeds == list(range(4200, 4208)):                           # K2、K3
        got = dict(clean_pending=tuple(tot(lambda r: r[p]["clean_pending"]) for p in POL),
                   clean_pending_nw=tuple(tot(lambda r: r[p]["clean_pending_nw"]) for p in POL),
                   n=tot(lambda r: r["n"]), det=tuple(tot(lambda r: r[p]["det"]) for p in POL),
                   differ=tot(lambda r: r["differ"]))
        for key, v in EXPECT.items():
            if got[key] != v:
                sys.exit(f"✗ K2／K3 {key}：得 {got[key]}，應為 {v}；停止，不寫結果")
        print("K1–K3 ✓")
    def spread(xs):
        return dict(median=statistics.median(xs), min=min(xs), max=max(xs))
    summ = {}
    for p in POL:
        pubs = sorted({v for r in rs for v in r[p]["pub"]})
        summ[p] = dict(
            totals={k: tot(lambda r: r[p][k]) for k in ("clean_pending", "clean_pending_nw", "det", "wait", "new_k", "new_k1", "new_other", "removed", "new_nw", "inj_with_new")},
            pub_total={v: tot(lambda r: r[p]["pub"].get(v, 0)) for v in pubs},
            per_seed=dict(wait_share_of_detected=spread([r[p]["wait"] / r[p]["det"] for r in rs]),
                          pub_share={v: spread([r[p]["pub"].get(v, 0) / r[p]["det"] for r in rs]) for v in pubs},
                          mean_new_pending_windows_per_injection=spread([(r[p]["new_k"] + r[p]["new_k1"] + r[p]["new_other"]) / r["n"] for r in rs]),
                          mean_new_node_windows_per_injection=spread([r[p]["new_nw"] / r["n"] for r in rs])))
    keys = sorted({k for r in rs for k in r["pair"]})
    out = dict(spec="D2_latency_spec.md v1", injections=tot(lambda r: r["n"]), differ=tot(lambda r: r["differ"]),
               summary=summ, pair_total={k: tot(lambda r: r["pair"].get(k, 0)) for k in keys}, seeds={str(r["seed"]): r for r in rs})
    os.makedirs(a.out)
    json.dump(out, open(os.path.join(a.out, "d2_latency.json"), "w"), indent=1, sort_keys=True)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
