#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""e38_wide.py — 放寬攻擊者改值範圍後之利用者重訓與評估（docs/thesis/E38_wide_range_spec.md）。
匯入 e33_stage2／e33s2_newseed／e33_stage1，不改既有檔；E33 之防禦端與輸出唯讀。
  e38_wide.py train OUT --run DIR --e31 DIR --e32 DIR [--workers 14]     利用者重訓（可續跑）
  e38_wide.py eval  OUT --run DIR --e31 DIR --e32 DIR                    開發保留 seed 評估 ＋ W-3、W-4
  e38_wide.py evalnew OUT --run DIR --e31 DIR --e32 DIR                  新 seed 4208–4215（須先完成 eval）
  e38_wide.py report OUT --dev-report F --new-report F --capability F"""
import argparse, collections, json, multiprocessing as mp, os, random, statistics, sys, time
import numpy as np
import psro as P
import e33_stage1 as S1
import e33_stage2 as E2
import e33s2_newseed as NS

A_LO, A_HI = 0.05, 2.5
FOLDS, TSEEDS, ATT = E2.FOLDS, E2.TSEEDS, 3
SMOKE = bool(os.environ.get("E38_SMOKE"))
ARMS3 = ("D0", "L", "R")
if SMOKE:
    FOLDS, TSEEDS, ARMS3, ATT = [0], [0], ("D0",), 2
FLOOR = E2.FLOOR if hasattr(E2, "FLOOR") else {"kind": "floor", "name": "D0_rules"}


def winit(counter, e31, e32, new=False):
    E2.init(counter, e31, e32)
    G = P._W["G"]
    G.A_MIN, G.A_MAX = A_LO, A_HI
    assert (G.A_MIN, G.A_MAX, G.DELTA) == (A_LO, A_HI, 0.05), "W-1"
    if new:
        NS.patch({s: (NS.NEW_AUX, NS.NEW_ANCHOR) for s in NS.NEW}, set())


def eval_job(j):
    if E2.done(j["path"]):
        return
    seed = j["seed"] if "seed" in j else P._W["ds"].files[j["fold"]]
    t0 = time.time()
    atk = E2.load_atk(j["atk"])
    st = {"n": 0, "lo": 9.0, "hi": 0.0, "below_05": 0, "above_15": 0}
    orig = atk.multiplier

    def track(ep):
        v = orig(ep)
        if v is not None:
            st["n"] += 1; st["lo"] = min(st["lo"], v); st["hi"] = max(st["hi"], v)
            st["below_05"] += v < 0.5; st["above_15"] += v > 1.5
        return v
    atk.multiplier = track
    res, used = E2.isolated(lambda: E2.counts(E2.load_det(j["det"]), seed, None, atk, j["record"], fixed=True), {seed}, None, j["path"])
    S1.write(j["path"], dict(res, job=j, opened=used, mult=st, secs=time.time() - t0))


def w4_job(j):
    G = P._W["G"]
    G.A_MIN, G.A_MAX = 0.5, 1.5
    try:
        held = P._W["ds"].files[j["fold"]]
        res, _ = E2.isolated(lambda: E2.counts(E2.load_det(j["det"]), held, None, E2.load_atk(j["atk"]), True, fixed=True), {held}, None, j["path"])
    finally:
        G.A_MIN, G.A_MAX = A_LO, A_HI
    old = json.load(open(j["path"]))
    return [k for k in ("counts", "steer", "lure", "fixed") if old[k] != json.loads(json.dumps(res[k]))]


def support_of(run, f, t):
    idx = json.load(open(os.path.join(run, "eval", f"f{f}_t{t}", "index.json")))
    return {arm: [(p, d) for p, d in idx["arms"][arm]["mix"]] for arm in ARMS3}, idx


def train_jobs(a):
    jobs = []
    for f in FOLDS:
        for t in TSEEDS:
            sup, _ = support_of(a.run, f, t)
            for arm in ARMS3:
                for k in range(ATT):
                    jobs.append({"path": os.path.join(a.out, "exploit", f"{arm}_f{f}_t{t}", f"x{k}.json"), "fold": f, "dets": sup[arm],
                                 "seed": E2.L.seed(f, t, 6 + 1, k, "exploit-wide"), "max": 20480 if SMOKE else 600000, "every": 10240 if SMOKE else 50000, "a": k})
    return jobs


def train(a):
    os.makedirs(a.out, exist_ok=True)
    jobs = train_jobs(a)
    if SMOKE:
        jobs = jobs[:2]
    print("train jobs", len(jobs), flush=True)
    counter = mp.Value("i", 0)
    with mp.Pool(a.workers, initializer=winit, initargs=(counter, a.e31, a.e32)) as pool:
        S1.guarded(pool, E2.atk_job, jobs)
    print("TRAIN DONE", flush=True)


def eval_jobs(a, new):
    ev = []
    for f in FOLDS:
        for t in TSEEDS:
            sup, idx = support_of(a.run, f, t)
            for arm in ARMS3:
                dets = {d["name"]: d for _, d in sup[arm]}
                for k in range(ATT):
                    x = json.load(open(os.path.join(a.out, "exploit", f"{arm}_f{f}_t{t}", f"x{k}.json")))
                    atk = {"name": f"W_{arm}_f{f}t{t}_a{k}", "kind": "ppo", "path": x["model"], "source": f"wide:{arm}", "a": k}
                    for name, d in dets.items():
                        for seed in (NS.NEW if new else [None]):
                            j = {"path": os.path.join(a.out, "evalnew" if new else "eval", f"f{f}_t{t}", f"{name}|{atk['name']}" + (f"|{seed}" if seed else "") + ".json"),
                                 "fold": f, "det": d, "atk": atk, "record": True}
                            if seed:
                                j["seed"] = seed
                            ev.append(j)
    return ev


def run_eval(a, new):
    jobs = eval_jobs(a, new)
    print("eval jobs", len(jobs), flush=True)
    counter = mp.Value("i", 0)
    with mp.Pool(a.workers, initializer=winit, initargs=(counter, a.e31, a.e32, new)) as pool:
        S1.guarded(pool, eval_job, jobs)
        if not new:                                           # W-3 重跑
            pick = random.Random(3203).sample(jobs, min(8, len(jobs)))
            keep = {}
            for j in pick:
                keep[j["path"]] = open(j["path"], "rb").read()
            tmp = [dict(j, path=j["path"] + ".rerun") for j in pick]
            S1.guarded(pool, eval_job, tmp)
            for j in pick:
                x, y = json.load(open(j["path"])), json.load(open(j["path"] + ".rerun"))
                if any(x[k] != y[k] for k in ("counts", "steer", "lure", "fixed")):
                    E2.stop(f"W-3 重跑不同 {j['path']}")
                os.remove(j["path"] + ".rerun")
            print("W-3 passed: 8 reruns identical", flush=True)
            rng, w4 = random.Random(3204), []
            while len(w4) < 4:
                f, t = rng.choice(FOLDS), rng.choice(TSEEDS)
                idx = json.load(open(os.path.join(a.run, "eval", f"f{f}_t{t}", "index.json")))
                arm = rng.choice(ARMS3)
                xs = [x for x in idx["attackers"] if x["source"] == f"exploit:{arm}"]
                x = rng.choice(xs); d = rng.choice(idx["arms"][arm]["mix"])[1]
                w4.append({"fold": f, "det": d, "atk": x, "path": os.path.join(a.run, "eval", f"f{f}_t{t}", f"{d['name']}|{x['name']}.json")})
            bad = pool.map(w4_job, w4, chunksize=1)
            if any(bad):
                E2.stop(f"W-4 與 E33 已存檔不同：{bad}")
            print("W-4 passed: 4 narrow-range replays identical to E33 stored files", flush=True)
    print("EVAL DONE", "new" if new else "dev", flush=True)


def rate(r, n, d):
    return r["counts"].get(n, 0) / r["counts"][d] if r["counts"].get(d) else 0.0


def collect(a, new):
    """→ {seed: {arm: {"E_own": float, "E_all":..., "regret":..., "mult": {...}}}}（fold×t 先彙整）"""
    root = os.path.join(a.out, "evalnew" if new else "eval")
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    for f in FOLDS:
        for t in TSEEDS:
            idx = json.load(open(os.path.join(a.run, "eval", f"f{f}_t{t}", "index.json")))
            for arm in ARMS3:
                sup = idx["arms"][arm]["mix"]
                for seed in (NS.NEW if new else [idx["held"]]):
                    per = []
                    for k in range(ATT):
                        an = f"W_{arm}_f{f}t{t}_a{k}"; E_own = E_all = reg = 0.0; mult = {"n": 0, "lo": 9.0, "hi": 0.0, "below_05": 0, "above_15": 0}
                        for p, d in sup:
                            r = json.load(open(os.path.join(root, f"f{f}_t{t}", f"{d['name']}|{an}" + (f"|{seed}" if new else "") + ".json")))
                            E_own += p * rate(r, "lure", "lure_opp"); E_all += p * r["fixed"]["lure_all"] / r["fixed"]["n"]
                            s = r["steer"]; reg += p * (s.get("post_regret", 0) / s["post_choice"] if s.get("post_choice") else 0.0)
                            m = r["mult"]
                            for q in ("n", "below_05", "above_15"): mult[q] += m[q]
                            mult["lo"] = min(mult["lo"], m["lo"]); mult["hi"] = max(mult["hi"], m["hi"])
                        per.append({"E_own": E_own, "E_all": E_all, "regret": reg, "mult": mult})
                    best = max(per, key=lambda x: x["E_own"])
                    out[seed][arm].append({"E_own": best["E_own"], "E_all": max(x["E_all"] for x in per), "regret": best["regret"],
                                           "lo": min(x["mult"]["lo"] for x in per), "hi": max(x["mult"]["hi"] for x in per),
                                           "below_05": sum(x["mult"]["below_05"] for x in per) / max(1, sum(x["mult"]["n"] for x in per))})
    return out


def tci(x):
    n = len(x); m = statistics.mean(x); h = {7: 2.364624}[n - 1] * statistics.stdev(x) / n ** .5
    return m, m - h, m + h


def report(a):
    res = {}
    for nm, new in (("dev", False), ("new", True)):
        if new and not os.path.isdir(os.path.join(a.out, "evalnew")):
            continue
        c = collect(a, new)
        seeds = sorted(c)
        agg = {arm: {} for arm in ARMS3}
        for arm in ARMS3:
            es = [statistics.median(r["E_own"] for r in c[s][arm]) if new else statistics.mean(r["E_own"] for r in c[s][arm]) for s in seeds]
            agg[arm] = {"E_own_per_seed": dict(zip(seeds, es)), "E_own_mean": statistics.mean(es),
                        "E_all_mean": statistics.mean(statistics.mean(r["E_all"] for r in c[s][arm]) for s in seeds),
                        "regret_mean": statistics.mean(statistics.mean(r["regret"] for r in c[s][arm]) for s in seeds),
                        "mult_lo": min(r["lo"] for s in seeds for r in c[s][arm]), "mult_hi": max(r["hi"] for s in seeds for r in c[s][arm]),
                        "below_05_share": statistics.mean(r["below_05"] for s in seeds for r in c[s][arm])}
        diffs = {}
        for x, y in (("L", "D0"), ("R", "D0"), ("L", "R")):
            d = [100 * (agg[x]["E_own_per_seed"][s] - agg[y]["E_own_per_seed"][s]) for s in seeds]
            m, lo, hi = tci(d); diffs[f"{x}-{y}"] = {"mean_pp": m, "t_lo": lo, "t_hi": hi, "neg": sum(v < 0 for v in d)}
        res[nm] = {"arms": agg, "diffs": diffs}
        print(f"== {nm}")
        for arm in ARMS3:
            g = agg[arm]; print(f"  {arm}: E_wide {100*g['E_own_mean']:.2f} % E_all {100*g['E_all_mean']:.2f} % regret {100*g['regret_mean']:.2f} % mult [{g['mult_lo']:.2f}, {g['mult_hi']:.2f}] below0.5 {100*g['below_05_share']:.1f} %")
        for k, v in diffs.items(): print(f"  diff {k}: {v['mean_pp']:+.2f} [{v['t_lo']:+.2f}, {v['t_hi']:+.2f}] neg {v['neg']}/8")
    json.dump(res, open(os.path.join(a.out, "report.json"), "w"), indent=1)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["train", "eval", "evalnew", "report"]); ap.add_argument("out")
    ap.add_argument("--run"); ap.add_argument("--e31"); ap.add_argument("--e32"); ap.add_argument("--workers", type=int, default=14)
    a = ap.parse_args()
    {"train": train, "eval": lambda x: run_eval(x, False), "evalnew": lambda x: run_eval(x, True), "report": report}[a.cmd](a)


if __name__ == "__main__":
    main()
