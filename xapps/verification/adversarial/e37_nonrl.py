#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""e37_nonrl.py — 非 RL 學習對照（docs/thesis/E37_nonRL_control_spec.md）。
梯度提升樹（sklearn GradientBoostingClassifier）二元分類「此 (節點, 秒) 之上報是否被竄改」，輸入與 TL⁺ 相同之觀測（det_obs_th，plus 版）；
動作 ⊂ TL⁺ 動作集：門檻不動（STAY）＋ 標籤 ∈ {依下限, low-trust}；分數 ≥ θ 且下限為 trusted 才標 low-trust。θ 於驗證 seed 以 E31／E32 之合格規則選。
  e37_nonrl.py dev OUT --e32 DIR [--workers 14]       開發 seed：訓練、選 θ、保留 seed 評估（含 K-A、K-B）
  e37_nonrl.py new OUT --dev DIR [--workers 14]       新 seed 4208–4215（凍結模型與 θ；估計量為該 fold 之 6 個訓練 seed）
  e37_nonrl.py report OUT [--new NEWDIR]"""
import argparse, collections, json, multiprocessing as mp, os, pickle, random, statistics, sys
import numpy as np
import psro as P
import defender_pair as D
import rule_baseline as R

STAY_ACT = 4 * 3
THETAS = (0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95)
SCEN = R.SCEN
DRIFT = D.DRIFT
TSEEDS = (0, 1, 2)
SMOKE = bool(os.environ.get("E37_SMOKE"))


class Collector:
    det_mode, obs_plus, name = "TL", True, "collect"

    def __init__(self):
        self.X, self.y = [], []

    def __call__(self, ep, j):
        self.X.append(ep.det_obs_th(j)); self.y.append(int(ep.is_tampered(j)))
        return STAY_ACT


class SkPolicy:
    det_mode, obs_plus = "TL", True

    def __init__(self, model, theta, name="E37"):
        self.model, self.theta, self.name = model, theta, f"{name}@{theta}"

    def batch(self, obs, masks):
        p = self.model.predict_proba(obs)[:, 1] if self.theta != float("inf") else np.zeros(len(obs))
        lab = ((p >= self.theta) & masks[:, STAY_ACT + 1]).astype(int)
        return STAY_ACT + lab

    def __call__(self, ep, j):
        return int(self.batch(ep.det_obs_th(j)[None, :], ep.mask_th(j)[None, :])[0])


def collect(seed, held):
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    sd = ds.get(seed, held)
    col = Collector()
    for cell in sd.cells_all:
        atk = G.ScriptedAttack(*DRIFT)
        ep = E.new_episode(sd, cell); ep.det_mode, ep.obs_plus = "TL", True
        while ep.k < sd.n:
            ep.begin(multiplier=atk.multiplier(ep)); G.B.decide_pending(ep, col); ep.end()
    return np.asarray(col.X, dtype=np.float32), np.asarray(col.y)


def rate(c, a, b):
    return c["counts"][a] / c["counts"][b] if c["counts"].get(b) else 0.0


def train_job(j):
    from sklearn.ensemble import GradientBoostingClassifier
    fold, t = j
    tr, val, held = D.split(fold)
    def work():
        Xs, ys = zip(*[collect(s, held) for s in tr])
        X, y = np.concatenate(Xs), np.concatenate(ys)
        m = GradientBoostingClassifier(n_estimators=150, max_depth=3, learning_rate=0.1, subsample=0.8, random_state=t).fit(X, y)
        d0 = D.counts(P._W["E"].FloorDetector(), val, held, DRIFT)
        rows = []
        for th in THETAS:
            c = D.counts(SkPolicy(m, th), val, held, DRIFT)
            ok = rate(c, "clean_rej", "clean_n") <= rate(d0, "clean_rej", "clean_n") and rate(c, "clean_nontrust", "clean_n") <= rate(d0, "clean_nontrust", "clean_n")
            rows.append({"theta": th, "eligible": bool(ok), "score": round(rate(c, "det_R_all", "det_n_all"), 12),
                         "clean_rej": rate(c, "clean_rej", "clean_n"), "clean_nontrust": rate(c, "clean_nontrust", "clean_n")})
        el = [r for r in rows if r["eligible"]]
        best = max(el, key=lambda r: (r["score"], r["theta"])) if el else None
        return m, rows, best, int(len(y)), float(np.mean(y))
    (m, rows, best, n, pos), used = R.logged_get(work)
    want = sorted({(s, held) for s in tr + [val]}, key=str)
    if used != want:
        raise RuntimeError(f"K-C 隔離：fold {fold} t {t} 開啟 {used} ≠ {want}")
    theta = best["theta"] if best else float("inf")
    pol = SkPolicy(m, theta)
    scen = {sc: D.counts(pol, held, None, spec) for sc, spec in SCEN.items()}
    d0 = {sc: D.counts(P._W["E"].FloorDetector(), held, None, spec) for sc, spec in SCEN.items()}
    off = {sc: D.counts(SkPolicy(m, float("inf")), held, None, spec) for sc, spec in (("drift", DRIFT), ("clean", None))}
    for sc in off:                                           # K-A：θ=∞ 之政策 ＝ D0（扣除決策點定義之鍵）
        bad = R.same_counts(off[sc], d0[sc], skip=True)
        if bad:
            raise RuntimeError(f"K-A fold {fold} t {t} {sc}: {bad}")
    print("job", fold, t, "theta", theta, "n", n, "pos", round(pos, 3), flush=True)
    return {"fold": fold, "t": t, "held": held, "val": val, "theta": theta, "fallback": best is None, "grid": rows,
            "train_rows": n, "train_pos": pos, "scen": scen, "d0": d0, "model": pickle.dumps(m)}


def dev(a):
    os.makedirs(a.out)
    jobs = [(f, t) for f in range(8) for t in TSEEDS]
    if SMOKE:
        jobs = [(0, 0), (1, 1)]
    pk = [i for i in (0, 7, 13, 22) if i < len(jobs)]
    with mp.Pool(a.workers, initializer=P._init_worker) as pool:
        res = pool.map(train_job, jobs, chunksize=1)
        again = pool.map(train_job, [jobs[i] for i in pk], chunksize=1)
    for r, i in zip(again, pk):
        if json.dumps(r["scen"], sort_keys=True) != json.dumps(res[i]["scen"], sort_keys=True) or r["theta"] != res[i]["theta"]:
            raise RuntimeError(f"K-B 重跑不同 {jobs[i]}")
    print("K-A、K-B、K-C passed", flush=True)
    os.makedirs(os.path.join(a.out, "models"))
    for r in res:
        open(os.path.join(a.out, "models", f"f{r['fold']}_t{r['t']}.pkl"), "wb").write(r.pop("model"))
    json.dump({"eval": res}, open(os.path.join(a.out, "eval.json"), "w"))
    print("DONE", len(res), flush=True)


def new_job(j):
    import e32_newseed as EN
    seed, fold, t, path, theta = j
    tr, val, held = D.split(fold)
    EN.CUR.update(train=tr, val=val, held=held)
    pol = SkPolicy(pickle.load(open(path, "rb")), theta)
    d0f = P._W["E"].FloorDetector()
    out = {sc: D.counts(pol, seed, None, spec) for sc, spec in SCEN.items()}
    d0 = {sc: D.counts(d0f, seed, None, spec) for sc, spec in SCEN.items()}
    print("new", seed, fold, t, flush=True)
    return {"seed": seed, "fold": fold, "t": t, "theta": theta, "scen": out, "d0": d0}


def new(a):
    import e32_newseed as EN
    dev_eval = json.load(open(os.path.join(a.dev, "eval.json")))["eval"]
    os.makedirs(a.out)
    jobs = [(s, r["fold"], r["t"], os.path.join(a.dev, "models", f"f{r['fold']}_t{r['t']}.pkl"), r["theta"]) for s in EN.NEW for r in dev_eval]
    with mp.Pool(a.workers, initializer=EN.winit) as pool:
        res = pool.map(new_job, jobs, chunksize=1)
        pick = random.Random(3202).sample(range(len(jobs)), 6)
        again = pool.map(new_job, [jobs[i] for i in pick], chunksize=1)
    for i, r in zip(pick, again):
        if json.dumps(r["scen"], sort_keys=True) != json.dumps(res[i]["scen"], sort_keys=True):
            raise RuntimeError(f"N-2 重跑不同 {jobs[i][:3]}")
    print("N-2 passed", flush=True)
    json.dump({"eval": res}, open(os.path.join(a.out, "eval.json"), "w")); print("DONE", len(res), flush=True)


def mean(x):
    x = [v for v in x if v is not None]
    return statistics.fmean(x) if x else None


def seed_table(rows, key):
    """rows: [{seed|held, scen, d0}] → per seed per scenario averaged metrics"""
    per = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        s = r.get("seed", r.get("held"))
        for sc in SCEN:
            m = R.metrics(r["scen"][sc], r["d0"][sc]); m["fallback"] = r.get("theta") == float("inf")
            per[s][sc].append(m)
    out = {}
    for s, d in per.items():
        out[s] = {}
        for sc, lst in d.items():
            avg = {k: mean(m[k] for m in lst) for k in lst[0] if k != "fallback"}
            avg["fallback"] = sum(m["fallback"] for m in lst); avg["n"] = len(lst)
            avg["reach"] = bool(avg["clean_nontrust"] <= 0 and avg["clean_rej"] <= 0 and avg["tam_nontrust"] > 0)
            out[s][sc] = avg
    return out


def report(a):
    res = {}
    for nm, path in (("dev", a.out), ("new", a.new)):
        if not path:
            continue
        rows = json.load(open(os.path.join(path, "eval.json")))["eval"]
        res[nm] = seed_table(rows, nm)
        print(f"== {nm} (drift) per seed: clean_nontrust / clean_rej / tam_nontrust (‰ vs D0) / fallback")
        for s in sorted(res[nm]):
            x = res[nm][s]["drift"]
            print(f"  {s}: block {x['clean_nontrust']:+7.1f} rej {x['clean_rej']:+6.1f} flag {x['tam_nontrust']:+7.1f} fb {x['fallback']}/{x['n']} reach {x['reach']} lure {x['lure']} D0 {x['lure_D0']}")
    json.dump(res, open(os.path.join(a.out, "report.json"), "w"), indent=1)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["dev", "new", "report"]); ap.add_argument("out")
    ap.add_argument("--dev"); ap.add_argument("--new"); ap.add_argument("--e32"); ap.add_argument("--workers", type=int, default=14)
    a = ap.parse_args()
    {"dev": dev, "new": new, "report": report}[a.cmd](a)


if __name__ == "__main__":
    main()
