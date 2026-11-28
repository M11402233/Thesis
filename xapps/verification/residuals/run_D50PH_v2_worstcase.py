#!/usr/bin/env python3
"""run_D50PH_v2_worstcase.py — 防禦規格 v2 §11：刪除攻擊之受害者選擇（fixed／causal／oracle）。"""
import os, json, argparse, collections, itertools, multiprocessing as mp
import numpy as np
import ho_fusion as H
import ho_fusion_v2 as V
import run_D50PH_attacks as A
import run_D50PH_v2_compare as C

N, MID = A.N, A.MID
G = C.G
NS = (1, 2, 3, 4)
STRATS = ("fixed", "causal", "oracle")


def cand_causal(ev_x, k):
    cur = [(a, b) for w, a, b in ev_x if w == k]
    past = [b for w, a, b in ev_x if w <= k - 1]
    if cur:
        return frozenset({c for ab in cur for c in ab} | ({past[-1]} if past else set()))
    return frozenset({past[-1]}) if past else V.ALL


def scope_of(strategy, ev, x, k):
    if strategy == "causal":
        return cand_causal(ev.get(x, []), k)
    c, cand = V.attribute(ev.get(x, []), k)
    return frozenset() if c is not None else cand          # oracle：已可定位者不產生 hold


def choose(strategy, ok, n, ev, k, j):
    """ok：可刪成員（IMSI 排序）。回傳 n 人組合；不足回傳 None。"""
    if len(ok) < n:
        return None
    if strategy == "fixed":
        return tuple(ok[:n])
    sc = {x: scope_of(strategy, ev, x, k) - {j} for x in ok}
    best, bs = None, -1
    for combo in itertools.combinations(ok, n):            # 字典序；嚴格大於才更新
        s = len(frozenset().union(*[sc[x] for x in combo]))
        if s > bs:
            best, bs = combo, s
            if s == 6:
                break
    return best


def op_for(strategy, n, ev, j, k):
    def op(rows):
        ok, dual = A.deletable(rows, j)
        gone = choose(strategy, ok, n, ev, k, j)
        if gone is None:
            return None, set(), dual
        g = set(gone)
        return [r for r in rows if not (r[0] == j and r[1] in g)], g, dual
    return op


def apply(D, j, wins, strategy, n, ev, keep):
    ok, scopes = [], []
    for k in wins:
        op = op_for(strategy, n, ev, j, k)
        r2, gone, _ = op(D["mm_rows"][k])
        if r2 is None:
            continue
        ok.append(k)
        cur = set()
        for x in gone:
            c, cand = V.attribute(ev.get(x, []), k)
            if c is None:
                cur |= cand
        scopes.append(len(cur - {j}))
    if not ok:
        return None, ok, scopes
    # 一次套用全部窗（每窗之受害者依該窗決定）
    E = dict(D); E["mm_rows"] = dict(D["mm_rows"]); E["serv"] = dict(D["serv"]); E["ci"] = dict(D["ci"]); E["si"] = dict(D["si"])
    for k in ok:
        r2, gone, _ = op_for(strategy, n, ev, j, k)(D["mm_rows"][k])
        E["mm_rows"][k] = r2
        E["serv"][k], _ = H.serving_window(r2)
        E["ci"][k] = (H.lists_of(r2), D["ci"][k][1])
        if not keep:
            E["si"][k] = A.drop_samples(D["si"][k], j, gone)
    return E, ok, scopes


def record(c, att, clean, j, wins, scopes):
    C.measure(c, "v", att, clean, j, wins, False)
    for s in scopes:
        c[f"scope_{s}"] += 1
    for k in wins:
        others = [n for (kk, n) in clean if kk == k and n != j]
        c["inj_windows"] += 1
        c["inj_all_others_unadmitted"] += bool(others) and not any(att.get((k, n), (False,))[0] for n in others)


def task(arg):
    s, j = arg
    D, ev = G["D"][s], V.index_events(G["D"][s]["events"])
    out = collections.defaultdict(collections.Counter)
    for keep in (False, True):
        v = "keepdelay" if keep else "full"
        cache = {}                                      # (k, 被刪集合) → v2 註記；相同注入必得相同結果
        for n in NS:
            for st in STRATS:
                # 持續
                E, ok, sc = apply(D, j, range(MID, N), st, n, ev, keep)
                if E is not None:
                    for ver in ("v1", "v2"):
                        c = out[f"persist|{n}|{v}|{st}|{ver}"]
                        record(c, C.run_ver(E, s, ver), G["clean"][(s, ver, "now")], j, ok, sc)
                # 單窗
                for k in range(N):
                    E, ok, sc = apply(D, j, [k], st, n, ev, keep)
                    if E is None:
                        continue
                    key = (k, frozenset(op_for(st, n, ev, j, k)(D["mm_rows"][k])[1]))
                    if key not in cache:
                        cache[key] = C.run_ver(E, s, "v2")
                    record(out[f"single|{n}|{v}|{st}|v2"], cache[key], G["clean"][(s, "v2", "now")], j, ok, sc)
    return s, j, {k: dict(x) for k, x in out.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True); ap.add_argument("--clean-ref", required=True); ap.add_argument("--compare-ref", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--cells", default="2,3,4,5,6,7,8"); ap.add_argument("--test-seeds", default=None)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    os.environ["ZT_DELAY_SOURCE"] = "percell_uemed"; os.environ["ZT_FUSION_ORDER"] = "severity"
    seeds = [str(x) for x in range(4200, 4208)]
    D = {s: H.load_seed(os.path.join(a.root, f"D50PH_ues50_t300_seed{s}_aux")) for s in seeds}
    G.update(D=D, scale={}, base={}, clean={})
    tests = a.test_seeds.split(",") if a.test_seeds else seeds
    for s in tests:
        train = [t for t in seeds if t != s]
        vals = np.array([v for t in train for k in D[t]["si"] for c, u in D[t]["si"][k].items() if c in H.MMW for v in u.values() if v is not None])
        G["scale"][s] = 1.4826 * (float(np.median(np.abs(vals - np.median(vals)))) + 1e-9)
        dw = collections.defaultdict(list)
        for t in train:
            for i, v in H.dwell_from(D[t]).items():
                dw[i] += v
        G["base"][s] = H.d1_baseline(dw)
        raw = H.run_seed(D[s], G["scale"][s], G["base"][s])[0]
        if json.dumps(raw, ensure_ascii=False) != json.dumps(json.load(open(os.path.join(a.clean_ref, f"annotations_{s}.json"))), ensure_ascii=False):
            raise SystemExit(f"✗ K-v1：seed {s}")
        for ver in ("v1", "v2"):
            G["clean"][(s, ver, "now")] = C.run_ver(D[s], s, ver)
        if {k for k, v in G["clean"][(s, "v1", "now")].items() if v[0]} != {k for k, v in G["clean"][(s, "v2", "now")].items() if v[0]}:
            raise SystemExit(f"✗ K-v2：seed {s}")
        print("clean ok", s, flush=True)
    ref = json.load(open(os.path.join(a.compare_ref, "v2_compare.json")))["results"]
    cells = [int(x) for x in a.cells.split(",")]
    R = collections.defaultdict(dict)
    with mp.get_context("fork").Pool(a.workers) as pool:
        for s, j, o in pool.imap_unordered(task, [(s, j) for s in tests for j in cells]):
            for ver in ("v1", "v2"):                         # K-fix
                mine, theirs = o[f"persist|1|full|fixed|{ver}"], ref[s][str(j)][f"E7_+0/-1_full|{ver}|now"]
                for key in ("att_n", "att_admit", "oth_base", "oth_lost", "spill_base", "spill_lost"):
                    if mine.get(key, 0) != theirs.get(key, 0):
                        raise SystemExit(f"✗ K-fix {s}/{j}/{ver} {key}: {mine.get(key)} != {theirs.get(key)}")
            R[s][j] = o; print(s, j, "done", flush=True)
    json.dump({"spec": "docs/thesis/defense_spec_v2_draft.md §11", "results": R}, open(os.path.join(a.out, "worstcase.json"), "w"), sort_keys=True)
    T = collections.defaultdict(collections.Counter); P = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    for s in R:
        for j in R[s]:
            for k, v in R[s][j].items():
                T[k].update(v); P[k][s].update(v)
    summ = {}
    for k, v in sorted(T.items()):
        rates = [P[k][s]["oth_lost"] / P[k][s]["oth_base"] for s in P[k] if P[k][s]["oth_base"]]
        summ[k] = dict(v, oth_lost_frac=round(v["oth_lost"] / v["oth_base"], 4) if v["oth_base"] else None,
                       seed_min=round(min(rates), 4) if rates else None, seed_max=round(max(rates), 4) if rates else None,
                       all_others_frac=round(v["inj_all_others_unadmitted"] / v["inj_windows"], 4) if v["inj_windows"] else None)
    json.dump(summ, open(os.path.join(a.out, "summary.json"), "w"), indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
