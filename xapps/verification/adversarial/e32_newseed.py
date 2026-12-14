#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""e32_newseed.py — E32 於新 seed 4208–4215 之正式判定（docs/thesis/E32_rule_baseline_spec.md §6、§11.3）。
凍結：開發階段各 fold 之選定規則（selection.json 之 main 版）與 C-TL⁺ 選定模型（E31 selection.json），不重選、不重訓。
估計量：各 fold 沿用其選擇時之 6 個訓練 seed（排除 {新 seed, 保留 h, 驗證 v}）。
  e32_newseed.py eval   OUT --e31 DIR --e32 DIR [--workers 12]
  e32_newseed.py report OUT"""
import argparse, collections, json, multiprocessing as mp, os, random, statistics, sys
import psro as P
import defender_pair as D
import rule_baseline as R
import e33s2_newseed as NS

NEW, DEV = NS.NEW, NS.DEV
CUR = {}
SC = R.SCEN


def winit():
    P._init_worker()
    G, ds = P._W["G"], P._W["ds"]
    if G.SEEDS != DEV:
        raise RuntimeError("H-4：估計量集合不是 4200–4207")
    raw0, init0, dev_anchor, get0 = G.raw_seed, G.SeedData.__init__, G.ANCHOR, ds.get

    def raw_seed(s):
        if s in NEW and s not in G._RAW:
            G._RAW[s] = G.H.load_seed(os.path.join(NS.NEW_AUX, NS.AUX_FMT.format(s)))
        return raw0(s)

    def init(self, seed, exclude):
        if seed in NEW:
            tr = [t for t in G.SEEDS if t not in exclude]
            if len(tr) != 6 or seed not in exclude or CUR.get("train") != tr:
                raise RuntimeError(f"H-4：seed {seed} 之估計量來源 {tr}（應為該 fold 之 6 個訓練 seed {CUR.get('train')}）")
            G.ANCHOR = NS.NEW_ANCHOR
        try:
            init0(self, seed, exclude)
        finally:
            G.ANCHOR = dev_anchor

    def get(seed, test=None):
        if seed in NEW:
            excl = frozenset({seed, CUR["held"], CUR["val"]})
            key = (seed, excl)
            if key not in ds._c:
                ds._c[key] = G.SeedData(seed, excl)
            return ds._c[key]
        return get0(seed, test)
    G.raw_seed, G.SeedData.__init__, ds.get = raw_seed, init, get


def job(j):
    seed, fold, key, desc = j
    tr, val, held = D.split(fold)
    CUR.update(train=tr, val=val, held=held)
    det = R.make_det(desc)
    out = {sc: D.counts(det, seed, None, spec) for sc, spec in SC.items()}
    res = {"seed": seed, "fold": fold, "key": key, "scen": out, "train": tr, "val": val, "held": held}
    if desc.get("bins"):
        sd = P._W["ds"].get(seed, None)
        G, E = P._W["G"], P._W["E"]
        atk = G.ScriptedAttack(*SC["drift"]); b = [[0, 0] for _ in R.BINS]
        for cell in sd.cells_all:
            ep = E.new_episode(sd, cell)
            ep.det_mode, ep.obs_plus = getattr(det, "det_mode", "F"), getattr(det, "obs_plus", False)
            while ep.k < sd.n:
                k = ep.k; ep.begin(multiplier=atk.multiplier(ep)); G.B.decide_pending(ep, det)
                if ep.tampered and cell in sd.nodes[k]:
                    m = round(ep.cur_mult, 6)
                    hit = [i for i, (a_, b_) in enumerate(R.BINS) if a_ <= m < b_]
                    b[hit[0]][0] += 1; b[hit[0]][1] += ep.final[(k, cell)][0] not in ("trusted", "hold", "absent")
                ep.end()
        c = out["drift"]["counts"]
        if sum(x[0] for x in b) != c.get("tam_n", 0) or sum(x[1] for x in b) != c.get("tam_nontrust", 0):
            raise RuntimeError(f"R-5 {seed} f{fold} {key}")
        res["bins"] = b
    print("eval", seed, fold, key, flush=True)
    return res


def run(a):
    e32 = json.load(open(os.path.join(a.e32, "eval.json")))
    sel = [s for s in e32["selection"] if s["version"] == "main"]
    e31sel = json.load(open(os.path.join(a.e31, "selection.json")))
    os.makedirs(a.out)
    jobs = []
    for seed in NEW:
        for f in range(8):
            jobs.append((seed, f, "D0", {"kind": "floor", "bins": True}))
            for s in (x for x in sel if x["fold"] == f):
                for fam, p in s["families"].items():
                    if p:
                        jobs.append((seed, f, f"main|{fam}", dict(kind="rule", fam=fam, bins=fam == "R-down", **{k: p[k] for k in ("L", "theta", "target")})))
            for s in e31sel:
                if s["arm"] == "C-TLp" and s["fold"] == f and s["selected"]:
                    path = os.path.join(a.e31, "models", f"C-TLp_t{s['t']}_f{s['fold']}", f"step{s['selected']}")
                    jobs.append((seed, f, f"C-TLp|{s['t']}|{s['selected']}", {"kind": "learned", "path": path, "obs": s["obs"], "bins": True}))
    print("jobs", len(jobs), flush=True)
    with mp.Pool(a.workers, initializer=winit) as pool:
        res = pool.map(job, jobs, chunksize=1)
        # N-2：8 個隨機工作重跑逐位相同
        rng = random.Random(3201)
        pick = rng.sample(range(len(jobs)), 8)
        again = pool.map(job, [jobs[i] for i in pick], chunksize=1)
    for i, r in zip(pick, again):
        if json.dumps(r["scen"], sort_keys=True) != json.dumps(res[i]["scen"], sort_keys=True):
            raise RuntimeError(f"N-2 重跑不同：{jobs[i][:3]}")
    print("N-2 passed: 8 reruns identical", flush=True)
    json.dump({"post_hoc_design": False, "spec": "E32 §6", "selection": sel, "e31_selection": [{k: s[k] for k in ("arm", "t", "fold", "held", "selected")} for s in e31sel],
               "eval": res}, open(os.path.join(a.out, "eval.json"), "w"))
    print("DONE", len(res), flush=True)


def mean(x):
    x = [v for v in x if v is not None]
    return statistics.fmean(x) if x else None


def report(a):
    E = json.load(open(os.path.join(a.out, "eval.json")))
    ev = {(x["seed"], x["fold"], x["key"]): x for x in E["eval"]}
    e31 = [s for s in E["e31_selection"] if s["arm"] == "C-TLp"]
    out, lines = {}, []
    for sc in SC:
        per = {}
        for seed in NEW:
            rows = {"rule": [], "TLp": []}; fold_rows = {"rule": {}, "TLp": {}}
            for f in range(8):
                d0 = ev[(seed, f, "D0")]["scen"][sc]
                x = ev.get((seed, f, "main|R-down"))
                m = R.metrics(x["scen"][sc] if x else d0, d0); m["fallback"] = x is None
                rows["rule"].append(m); fold_rows["rule"][f] = m
                lst = []
                for s in sorted((s for s in e31 if s["fold"] == f), key=lambda s: s["t"]):
                    xx = None if s["selected"] is None else ev[(seed, f, f"C-TLp|{s['t']}|{s['selected']}")]
                    mm = R.metrics(xx["scen"][sc] if xx else d0, d0); mm["fallback"] = xx is None; lst.append(mm)
                assert len(lst) == 3
                rows["TLp"].extend(lst); fold_rows["TLp"][f] = lst
            cell = {}
            for arm in ("rule", "TLp"):
                lst = rows[arm]
                avg = {k: mean(m[k] for m in lst) for k in lst[0] if k != "fallback"}
                avg["fallback"] = sum(m["fallback"] for m in lst)
                avg["reach"] = bool(avg["clean_nontrust"] <= 0 and avg["clean_rej"] <= 0 and avg["tam_nontrust"] > 0)
                cell[arm] = avg
            diff = cell["TLp"]["tam_nontrust"] - cell["rule"]["tam_nontrust"]
            cell["diff_flag"] = diff
            cell["gap"] = "TLp>+50" if diff > R.MARGIN else "rule>+50" if diff < -R.MARGIN else "within50"
            cell["folds"] = {arm: {str(f): fold_rows[arm][f] if arm == "rule" else mean_dict(fold_rows[arm][f]) for f in range(8)} for arm in ("rule", "TLp")}
            per[seed] = cell
        out[sc] = per
    v = out["drift"]
    extra = sum(1 for s in NEW if v[s]["TLp"]["reach"] and (not v[s]["rule"]["reach"] or v[s]["diff_flag"] > R.MARGIN))
    similar = sum(1 for s in NEW if v[s]["rule"]["reach"] and (not v[s]["TLp"]["reach"] or v[s]["diff_flag"] <= R.MARGIN))
    verdict = "學習版有額外增益" if extra >= 7 else "簡單方向規則已取得相近效果" if similar >= 7 else "未能分辨"
    cat = collections.Counter()
    for s in NEW:
        t, r = v[s]["TLp"]["reach"], v[s]["rule"]["reach"]
        cat["both" if t and r else "only_TLp" if t else "only_rule" if r else "neither"] += 1
    json.dump({"verdict": verdict, "n_extra": extra, "n_similar": similar, "category": dict(cat), "scen": out}, open(os.path.join(a.out, "report.json"), "w"), indent=1)
    print("verdict", verdict, "extra", extra, "similar", similar, dict(cat))
    for s in NEW:
        t, r = v[s]["TLp"], v[s]["rule"]
        print(f"{s} TLp block {t['clean_nontrust']:+7.1f} rej {t['clean_rej']:+6.1f} flag {t['tam_nontrust']:+7.1f} fb {t['fallback']}/24 reach {t['reach']} | rule block {r['clean_nontrust']:+7.1f} rej {r['clean_rej']:+6.1f} flag {r['tam_nontrust']:+7.1f} fb {r['fallback']}/8 reach {r['reach']} | diff {v[s]['diff_flag']:+.1f} {v[s]['gap']}")
    for sc in SC:
        for arm in ("rule", "TLp"):
            xs = [out[sc][s][arm] for s in NEW]
            print(f"[{sc}] {arm}: block {mean(x['clean_nontrust'] for x in xs):+.1f} rej {mean(x['clean_rej'] for x in xs):+.1f} flag {mean(x['tam_nontrust'] for x in xs):+.1f} lure {mean(x['lure'] for x in xs)} D0 {mean(x['lure_D0'] for x in xs)}")


def mean_dict(lst):
    return {k: mean(m[k] for m in lst) for k in lst[0] if k != "fallback"}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["eval", "report"]); ap.add_argument("out")
    ap.add_argument("--e31"); ap.add_argument("--e32"); ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args()
    run(a) if a.cmd == "eval" else report(a)


if __name__ == "__main__":
    main()
