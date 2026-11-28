#!/usr/bin/env python3
"""run_D50PH_v21_compare.py — 防禦規格 v2 §13：v2.1（初始可信歸屬）於刪除攻擊下之評估。開發用（舊 8 seed）。
- 初始歸屬來自 r12a 短跑之錨點紀錄（data/d50ph_r12a_prefix/seed<s>_on/R12_anchor_events.txt）；短跑之後之失效事件不可得（§13.5 假設）。
- 攻擊者依各版本之範圍重新挑選目標。主版本 causal_own 只用受測節點自身可得之歷史；全場資訊（causal、oracle）另列為較強資訊條件（§13.9）。
- Δ_A ∈ {0, 1}（§13.3）。Δ_A = 0 另做 keepdelay。
- 同一驅動程式另算 v2（init = {}）之持續攻擊列，須與 d50ph_v2_worstcase 逐項相同（K-drv）。
檢查：K-v1（v1 乾淨輸出 = d50ph_fusion_v1）；K-reg（init = {} 時 run_seed_v21 = run_seed_v2，乾淨 8 seed 逐位）；
      K-clean（v2.1 乾淨准入集合 = v2）；K-drv；同機重跑逐位相同（外部）。"""
import os, json, argparse, collections, itertools, multiprocessing as mp
import numpy as np
import ho_fusion as H
import ho_fusion_v2 as V
import ho_fusion_v21 as W21
import run_D50PH_attacks as A
import run_D50PH_v2_compare as C
import run_D50PH_v2_worstcase as WC

N, MID = A.N, A.MID
G = {}
NS = (1, 2, 3, 4)
STRATS = ("fixed", "causal_own", "causal", "oracle")
# causal_own：只用受測節點 j 自身可得之歷史（涉及 j 之換手事件；初始歸屬僅於其為 j 時可知）— 主版本（§13.9）
# causal    ：較強資訊條件（全場換手事件與全場初始歸屬；= §11 之 causal 加初始歸屬）
# oracle    ：具下一秒資訊之參考攻擊者（全場資訊；§11.2 用語）


def cand_causal_v21(ev_x, k, ia):
    cur = [(a, b) for w, a, b in ev_x if w == k]
    past = [b for w, a, b in ev_x if w <= k - 1]
    if cur:
        return frozenset({c for ab in cur for c in ab} | ({past[-1]} if past else ({ia} if ia is not None else set())))
    if past:
        return frozenset({past[-1]})
    return frozenset({ia}) if ia is not None else V.ALL


def scope_v21(strategy, ev, x, k, ia, j):
    if strategy == "causal_own":
        own = [e for e in ev.get(x, []) if j in (e[1], e[2])]
        return cand_causal_v21(own, k, ia if ia == j else None)
    if strategy == "causal":
        return cand_causal_v21(ev.get(x, []), k, ia)
    c, cand = W21.attribute_v21(ev.get(x, []), k, ia)
    return frozenset() if c is not None else cand


def choose(strategy, ok, n, ev, k, j, init):
    if len(ok) < n:
        return None
    if strategy == "fixed":
        return tuple(ok[:n])
    sc = {x: scope_v21(strategy, ev, x, k, init[x][k] if x in init else None, j) - {j} for x in ok}
    best, bs = None, -1
    for combo in itertools.combinations(ok, n):
        s = len(frozenset().union(*[sc[x] for x in combo]))
        if s > bs:
            best, bs = combo, s
            if s == 6:
                break
    return best


def apply(D, j, wins, strategy, n, ev, keep, init):
    E = dict(D); E["mm_rows"] = dict(D["mm_rows"]); E["serv"] = dict(D["serv"]); E["ci"] = dict(D["ci"]); E["si"] = dict(D["si"])
    ok, scopes, gones = [], [], {}
    for k in wins:
        rows = D["mm_rows"][k]
        cand, _ = A.deletable(rows, j)
        gone = choose(strategy, cand, n, ev, k, j, init)
        if gone is None:
            continue
        g = set(gone); gones[k] = frozenset(g)
        r2 = [r for r in rows if not (r[0] == j and r[1] in g)]
        E["mm_rows"][k] = r2
        E["serv"][k], _ = H.serving_window(r2)
        E["ci"][k] = (H.lists_of(r2), D["ci"][k][1])
        if not keep:
            E["si"][k] = A.drop_samples(D["si"][k], j, g)
        ok.append(k)
        cur = set()
        for x in g:
            c, cs = W21.attribute_v21(ev.get(x, []), k, init[x][k] if x in init else None)
            if c is None:
                cur |= cs
        scopes.append(len(cur - {j}))
    return (E if ok else None), ok, scopes, gones


def run(E, s, init):
    return C.amap(W21.run_seed_v21(E, G["scale"][s], G["base"][s], init), "v2")


def task(arg):
    s, j = arg
    D, ev = G["D"][s], V.index_events(G["D"][s]["events"])
    out = collections.defaultdict(collections.Counter)
    plans = [(0, False, "v21"), (0, True, "v21"), (1, False, "v21"), (0, False, "v2"), (0, True, "v2")]
    for dA, keep, ver in plans:
        init = G["init"][(s, dA)] if ver == "v21" else {}
        clean = G["clean"][(s, ver, dA)]
        v = ("keepdelay" if keep else "full")
        tag = f"{ver}|dA{dA}" if ver == "v21" else "v2"
        cache = {}
        for n in NS:
            for st in STRATS:
                E, ok, sc, _ = apply(D, j, range(MID, N), st, n, ev, keep, init)
                if E is not None:
                    WC.record(out[f"persist|{n}|{v}|{st}|{tag}"], run(E, s, init), clean, j, ok, sc)
                if ver == "v2" and st != "causal_own":
                    continue                                    # v2 之其他單窗列已於 d50ph_v2_worstcase
                for k in range(N):
                    E, ok, sc, gones = apply(D, j, [k], st, n, ev, keep, init)
                    if E is None:
                        continue
                    key = (k, gones[k])
                    if key not in cache:
                        cache[key] = run(E, s, init)
                    WC.record(out[f"single|{n}|{v}|{st}|{tag}"], cache[key], clean, j, ok, sc)
    return s, j, {k: dict(x) for k, x in out.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True); ap.add_argument("--prefix", required=True); ap.add_argument("--clean-ref", required=True)
    ap.add_argument("--wc-ref", required=True); ap.add_argument("--out", required=True); ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--cells", default="2,3,4,5,6,7,8"); ap.add_argument("--test-seeds", default=None)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    os.environ["ZT_DELAY_SOURCE"] = "percell_uemed"; os.environ["ZT_FUSION_ORDER"] = "severity"
    seeds = [str(x) for x in range(4200, 4208)]
    D = {s: H.load_seed(os.path.join(a.root, f"D50PH_ues50_t300_seed{s}_aux")) for s in seeds}
    G.update(D=D, scale={}, base={}, clean={}, init={})
    tests = a.test_seeds.split(",") if a.test_seeds else seeds
    diag = {}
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
        v2 = V.run_seed_v2(D[s], G["scale"][s], G["base"][s])
        if json.dumps(W21.run_seed_v21(D[s], G["scale"][s], G["base"][s], {}), sort_keys=True) != json.dumps(v2, sort_keys=True):
            raise SystemExit(f"✗ K-reg：seed {s}")
        anc = W21.parse_anchor(os.path.join(a.prefix, f"seed{s}_on", "R12_anchor_events.txt"))
        lists = {k: D[s]["ci"][k][1] for k in range(N)}
        ev = V.index_events(D[s]["events"])
        G["clean"][(s, "v2", 0)] = C.amap(v2, "v2")
        dg = {}
        for dA in (0, 1):
            tl, st = W21.init_timeline(anc, D[s]["T"], lists, dA)
            G["init"][(s, dA)] = tl
            cl = run(D[s], s, tl)
            G["clean"][(s, "v21", dA)] = cl
            if {k for k, x in cl.items() if x[0]} != {k for k, x in G["clean"][(s, "v2", 0)].items() if x[0]} or set(cl) != set(G["clean"][(s, "v2", 0)]):
                raise SystemExit(f"✗ K-clean：seed {s} dA {dA}")
            # 診斷：初始歸屬覆蓋與矛盾（乾淨資料）
            c = collections.Counter(st)
            for x in {i for k in range(N) for i in lists[k]}:
                E = ev.get(x, [])
                first = E[0] if E else None
                ia0 = tl.get(x, [None])[0]
                if first is not None and tl.get(x) and tl[x][min(first[0], N - 1)] is not None and tl[x][min(first[0], N - 1)] != first[1]:
                    c["first_ho_source_ne_init"] += 1
                for k in range(N):
                    if x not in lists[k]:
                        continue
                    ia = tl[x][k] if x in tl else None
                    v2c, _ = V.attribute(E, k); v21c, cand21 = W21.attribute_v21(E, k, ia)
                    c["ue_windows"] += 1
                    c["v2_located"] += v2c is not None; c["v21_located"] += v21c is not None
                    c["v2_all"] += (v2c is None and V.attribute(E, k)[1] == V.ALL); c["v21_all"] += (v21c is None and cand21 == V.ALL)
                    if v21c is not None and x in D[s]["serv"][k] and D[s]["serv"][k][x] is not None:
                        c["v21_loc_checked"] += 1; c["v21_loc_agree_list"] += v21c == D[s]["serv"][k][x]
                c["ues_with_init"] += ia0 is not None
            dg[dA] = dict(c)
        diag[s] = dg
        print("clean ok", s, json.dumps(dg), flush=True)
    json.dump(diag, open(os.path.join(a.out, "diag_clean.json"), "w"), indent=1, sort_keys=True)
    ref = json.load(open(os.path.join(a.wc_ref, "worstcase.json")))["results"]
    cells = [int(x) for x in a.cells.split(",")]
    R = collections.defaultdict(dict)
    with mp.get_context("fork").Pool(a.workers) as pool:
        for s, j, o in pool.imap_unordered(task, [(s, j) for s in tests for j in cells]):
            for key, v in o.items():                                       # K-drv
                if key.endswith("|v2") and "|causal_own|" not in key:
                    theirs = ref[s][str(j)].get(key)
                    if theirs is None or any(v.get(f, 0) != theirs.get(f, 0) for f in set(v) | set(theirs)):
                        raise SystemExit(f"✗ K-drv {s}/{j}/{key}")
            R[s][j] = o; print(s, j, "done", flush=True)
    json.dump({"spec": "docs/thesis/defense_spec_v2_draft.md §13", "results": R}, open(os.path.join(a.out, "v21.json"), "w"), sort_keys=True)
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
