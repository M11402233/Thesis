#!/usr/bin/env python3
"""run_E35v2.py — E35 v2（規格 docs/thesis/E35_simple_locate_spec.md §9）：新 seed、多報（灌水）、B-last-wait。
規則：v21（凍結）、blast（B-last，當窗事件）、lag1（B-last-lag1）；B-last-wait 之准入 = blast，另計延後發布。
攻擊（持續 150–299 秒，full）：刪除 fixed／causal_own／causal；fab；replace（causal_own 刪 n ＋ n 假）；claim（n 個真實 UE）。
--set dev：開發 seed，留一估計量，K-1（v21 刪除 causal_own 列 = v21.json）、K-4（blast／lag1 刪除列 = v1／v1.1 e35.json）。
--set new：新 seed 4208–4215，估計量 = 4200–4207 全部（K-7）。"""
import os, sys, json, argparse, collections, multiprocessing as mp
import numpy as np
import ho_fusion as H
import ho_fusion_v2 as V
import ho_fusion_v21 as W21
import run_D50PH_attacks as A
import run_D50PH_v2_compare as C
import run_D50PH_v2_worstcase as WC
import run_D50PH_v21_compare as R21
import simple_locate as S
import run_E35_simple_locate as E35

N, MID = A.N, A.MID
NS = (1, 2, 3, 4)
DEV = [str(x) for x in range(4200, 4208)]
NEW = [str(x) for x in range(4208, 4216)]
RULES = {"v21": None, "blast": 0, "lag1": 1}
DEL = ("fixed", "causal_own", "causal")
G = {}


def run_rule(rule, E, s, init):
    """回傳 (amap, ann)"""
    if rule == "v21":
        ann = W21.run_seed_v21(E, G["scale"][s], G["base"][s], init)
    else:
        S.LAG = RULES[rule]
        ann = S.run_seed_last(E, G["scale"][s], G["base"][s], init)
    return C.amap(ann, "v2"), ann


def delays(rule, E, ann, wins):
    """決策延後發布之窗數（§9.1）：v21 依註記；blast／lag1 = D2 待定；wait = 少報 UE 或 D2 待定。"""
    d2 = H.d2_eval(E["serv"], E["events"], N, policy="now")
    out = collections.Counter()
    pub = collections.defaultdict(int)
    for a in ann:
        pub[a["window"]] = max(pub[a["window"]], a["published_at_window"])
    for k in wins:
        mm, anc = E["ci"][k]
        union = set().union(*mm.values()) if mm else set()
        missing = bool(anc - union)
        out["n"] += 1
        if rule == "v21":
            out["delayed"] += pub[k] > k
        else:
            out["delayed"] += bool(d2[k]["pending"])
            out["delayed_wait"] += bool(d2[k]["pending"]) or missing
    return out


def own_history(D, j):
    """claim 用：last[x][k] = 窗 k 之前（< k）x 最後一次在 j 之真實名單之窗；無則不在 dict。"""
    last, cur = {}, {}
    for k in range(N):
        last[k] = dict(cur)
        for c, i, _ in D["mm_rows"][k]:
            if c == j and i < 9000:
                cur[i] = k
    return last


def apply_list(D, j, wins, op):
    """op(rows, k) → (rows2, gone) | None；回傳 (E, ok)"""
    E = dict(D); E["mm_rows"] = dict(D["mm_rows"]); E["serv"] = dict(D["serv"]); E["ci"] = dict(D["ci"]); E["si"] = dict(D["si"])
    ok = []
    for k in wins:
        r = op(D["mm_rows"][k], k)
        if r is None:
            continue
        r2, gone = r
        E["mm_rows"][k] = r2
        E["serv"][k], _ = H.serving_window(r2)
        E["ci"][k] = (H.lists_of(r2), D["ci"][k][1])
        if gone:
            E["si"][k] = A.drop_samples(D["si"][k], j, gone)
        ok.append(k)
    return (E if ok else None), ok


def make_op(rule, att, n, D, j, ev, init, hist):
    def delete_n(rows, k):
        cand, _ = A.deletable(rows, j)
        if rule == "v21":
            return R21.choose("causal_own", cand, n, ev, k, j, init)
        S.LAG = RULES[rule]
        return E35.choose_last("causal_own", cand, n, ev, k, j, init)

    def op(rows, k):
        if att == "fab":
            return A.add_fake(rows, j, n), set()
        if att == "replace":
            g = delete_n(rows, k)
            if g is None:
                return None
            g = set(g)
            return A.add_fake([r for r in rows if not (r[0] == j and r[1] in g)], j, n), g
        if att == "claim":
            mine = {i for c, i, _ in rows if c == j}
            anc = D["ci"][k][1]
            cand = sorted((x for x, w in hist[k].items() if x not in mine and x in anc), key=lambda x: (-hist[k][x], x))
            if len(cand) < n:
                return None
            return list(rows) + [(j, x, 3) for x in cand[:n]], set()
        raise ValueError(att)
    return op


def task(arg):
    s, j = arg
    D, init = G["D"][s], G["init"][s]
    ev = V.index_events(D["events"])
    hist = own_history(D, j)
    wins = range(MID, N)
    out = collections.defaultdict(collections.Counter)
    for rule in RULES:
        clean = G["clean"][s][rule]
        for n in NS:
            for st in DEL:                                   # 刪除：沿用 v1 之注入函式（K-1／K-4 須逐項相同）
                if rule == "v21":
                    E, ok, sc, _ = R21.apply(D, j, wins, st, n, ev, False, init)
                else:
                    S.LAG = RULES[rule]
                    E, ok, sc = E35.apply_last(D, j, wins, st, n, ev, init)
                if E is None:
                    continue
                am, ann = run_rule(rule, E, s, init)
                key = f"persist|{n}|full|{st}|{rule}"
                WC.record(out[key], am, clean, j, ok, sc)
                out[key].update({"dly_" + k: v for k, v in delays(rule, E, ann, ok).items()})
            for att in ("fab", "replace", "claim"):
                E, ok = apply_list(D, j, wins, make_op(rule, att, n, D, j, ev, init, hist))
                if E is None:
                    continue
                am, ann = run_rule(rule, E, s, init)
                key = f"{att}|{n}|{rule}"
                WC.record(out[key], am, clean, j, ok, [])
                out[key].update({"dly_" + k: v for k, v in delays(rule, E, ann, ok).items()})
    return s, j, {k: dict(x) for k, x in out.items()}


def estimators(train):
    D = G["D"]
    vals = np.array([v for t in train for k in D[t]["si"] for c, u in D[t]["si"][k].items() if c in H.MMW for v in u.values() if v is not None])
    scale = 1.4826 * (float(np.median(np.abs(vals - np.median(vals)))) + 1e-9)
    dw = collections.defaultdict(list)
    for t in train:
        for i, v in H.dwell_from(D[t]).items():
            dw[i] += v
    return scale, H.d1_baseline(dw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=["dev", "new"], required=True)
    ap.add_argument("--repo", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=12); ap.add_argument("--test-seeds", default=None)
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit("拒絕覆寫 " + a.out)
    os.environ["ZT_DELAY_SOURCE"] = "percell_uemed"; os.environ["ZT_FUSION_ORDER"] = "severity"
    R = os.path.join(a.repo, "data"); O = os.path.join(R, "results", "phase2")
    tests = DEV if a.set == "dev" else NEW
    if a.test_seeds:
        tests = [x for x in a.test_seeds.split(",")]
        assert set(tests) <= set(DEV if a.set == "dev" else NEW)
    D = {s: H.load_seed(os.path.join(R, "ues50_ph_r11_seeds", f"D50PH_ues50_t300_seed{s}_aux")) for s in DEV}
    for s in (tests if a.set == "new" else []):
        D[s] = H.load_seed(os.path.join(R, "ues50_ph_r11_heldout_seeds", f"D50PH_ues50_t300_seed{s}_aux"))
    assert set(D) == set(DEV) | (set(tests) if a.set == "new" else set()), "K-7：載入之 seed 不符"
    prefix = os.path.join(R, "d50ph_r12a_prefix" if a.set == "dev" else "d50ph_r12a_prefix_heldout")
    G.update(D=D, scale={}, base={}, init={}, clean={})
    os.makedirs(a.out)
    cdiff, cdelay = {}, {}
    for s in tests:
        train = [t for t in DEV if t != s]
        if a.set == "new":
            assert train == DEV, "K-7：估計量須為 4200–4207 全部"
        G["scale"][s], G["base"][s] = estimators(train)
        anc = W21.parse_anchor(os.path.join(prefix, f"seed{s}_on", "R12_anchor_events.txt"))
        lists = {k: D[s]["ci"][k][1] for k in range(N)}
        G["init"][s], _ = W21.init_timeline(anc, D[s]["T"], lists, 0)
        G["clean"][s] = {}
        for rule in RULES:
            am, ann = run_rule(rule, D[s], s, G["init"][s])
            G["clean"][s][rule] = am
            cdelay.setdefault(s, {})[rule] = dict(delays(rule, D[s], ann, range(N)))
        cv = G["clean"][s]["v21"]
        adm_v = {k for k, x in cv.items() if x[0]}
        cdiff[s] = {}
        for rule in ("blast", "lag1"):
            cb = G["clean"][s][rule]
            adm_b = {k for k, x in cb.items() if x[0]}
            cdiff[s][rule] = dict(admit_v21=len(adm_v), admit=len(adm_b), lost_vs_v21=len(adm_v - adm_b), gained_vs_v21=len(adm_b - adm_v))
        print("clean", s, json.dumps(cdiff[s]), json.dumps(cdelay[s]), flush=True)
    json.dump(cdiff, open(os.path.join(a.out, "clean_diff.json"), "w"), indent=1, sort_keys=True)
    json.dump(cdelay, open(os.path.join(a.out, "delay_clean.json"), "w"), indent=1, sort_keys=True)
    if a.set == "dev":
        ref21 = json.load(open(os.path.join(O, "d50ph_v21_compare", "v21.json")))["results"]
        ref0 = json.load(open(os.path.join(O, "e35_simple_locate", "e35.json")))["results"]
        ref1 = json.load(open(os.path.join(O, "e35_lag1", "e35.json")))["results"]
    Rr = collections.defaultdict(dict)

    def same(mine, theirs):
        if (mine is None) != (theirs is None):
            return False
        if mine is None:
            return True
        mine = {k: v for k, v in mine.items() if not k.startswith("dly_")}
        return all(mine.get(f, 0) == theirs.get(f, 0) for f in set(mine) | set(theirs))

    with mp.get_context("fork").Pool(a.workers) as pool:
        for s, j, o in pool.imap_unordered(task, [(s, j) for s in tests for j in H.MMW]):
            if a.set == "dev":
                for n in NS:
                    k1 = f"persist|{n}|full|causal_own|v21"
                    if not same(o.get(k1), ref21[s][str(j)].get(k1 + "|dA0")):
                        pool.terminate(); sys.exit(f"✗ K-1 {s}/{j}/{k1}")
                    for st in DEL:
                        for rule, ref in (("blast", ref0), ("lag1", ref1)):
                            k4 = f"persist|{n}|full|{st}|{rule}"
                            if not same(o.get(k4), ref[s][str(j)].get(f"persist|{n}|full|{st}|blast")):
                                pool.terminate(); sys.exit(f"✗ K-4 {s}/{j}/{k4}")
            Rr[s][j] = o; print(s, j, "done", flush=True)
    json.dump({"spec": "docs/thesis/E35_simple_locate_spec.md §9 (v2)", "set": a.set, "results": Rr},
              open(os.path.join(a.out, "e35v2.json"), "w"), sort_keys=True)
    T = collections.defaultdict(collections.Counter); P = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    for s in Rr:
        for j in Rr[s]:
            for k, v in Rr[s][j].items():
                T[k].update(v); P[k][s].update(v)
    summ = {}
    for k, v in sorted(T.items()):
        rates = {s: P[k][s]["oth_lost"] / P[k][s]["oth_base"] for s in P[k] if P[k][s]["oth_base"]}
        att = {s: P[k][s]["att_admit"] / P[k][s]["att_n"] for s in P[k] if P[k][s]["att_n"]}
        summ[k] = dict(v, oth_lost_frac=round(v["oth_lost"] / v["oth_base"], 4) if v["oth_base"] else None,
                       att_admit_frac=round(v["att_admit"] / v["att_n"], 4) if v["att_n"] else None,
                       delayed_frac=round(v["dly_delayed"] / v["dly_n"], 4) if v.get("dly_n") else None,
                       delayed_wait_frac=round(v["dly_delayed_wait"] / v["dly_n"], 4) if v.get("dly_n") and "dly_delayed_wait" in v else None,
                       per_seed={s: round(r, 4) for s, r in sorted(rates.items())},
                       per_seed_att={s: round(r, 4) for s, r in sorted(att.items())},
                       all_others_frac=round(v["inj_all_others_unadmitted"] / v["inj_windows"], 4) if v["inj_windows"] else None)
    json.dump(summ, open(os.path.join(a.out, "summary.json"), "w"), indent=1, sort_keys=True)
    print(("K-1、K-4 pass; " if a.set == "dev" else "K-7 pass; ") + "done", flush=True)


if __name__ == "__main__":
    main()
