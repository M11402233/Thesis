#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""e33_probe.py — E33 §7 資源量測與流程試跑（docs/thesis/E33_adaptation_spec.md v0）。
只寫時間、記憶體、步數與是否完成；不輸出任何偵測效能。不改既有檔、不寫資料目錄。
usage（環境同 E31）: e33_probe.py OUT --e31 <E31 out 目錄>"""
import argparse, json, multiprocessing as mp, os, signal, sys, time

import psro as P
import defender_pair as D
import rule_baseline as R

STEPS = 20480
CPUS = list(range(2, 16))
FLOOR_MB, NEXT_MB = 10000, 12000
FOLD = 0


def meminfo(key):
    for l in open("/proc/meminfo"):
        if l.startswith(key + ":"):
            return int(l.split()[1]) / 1024


def pss(pid="self"):
    for l in open(f"/proc/{pid}/smaps_rollup"):
        if l.startswith("Pss:"):
            return int(l.split()[1]) / 1024


def init(counter):
    with counter.get_lock():
        i = counter.value
        counter.value += 1
    os.sched_setaffinity(0, {CPUS[i % len(CPUS)]})
    open("/proc/self/oom_score_adj", "w").write("800")
    P._init_worker()
    P.DET_KEYS = ("det_R_all", "det_n_all")


def start_model(e31):
    sel = json.load(open(os.path.join(e31, "selection.json")))
    s = next(x for x in sel if (x["arm"], x["t"], x["fold"]) == ("C-TLp", 0, FOLD))
    return os.path.join(e31, "models", f"C-TLp_t0_f{FOLD}", f"step{s['final']}"), s["lambda_log"][-1][3]


def learned(e31):
    return D.learned(start_model(e31)[0], "plus")


def m1(e31):
    """TL⁺ 接續訓練"""
    from sb3_contrib import MaskablePPO
    G, ds = P._W["G"], P._W["ds"]
    tr, _, held = D.split(FOLD)
    path, lam = start_model(e31)
    env = D.pair_env_class()(ds, tr, held, [G.ScriptedAttack("step", 1.5)], [1.0], seed=3300, det_mode="TL", obs_plus=True)
    env.lam = lam
    m = MaskablePPO.load(path, env=env, device="cpu")
    log = []
    t = time.time()
    m.learn(STEPS, reset_num_timesteps=True, callback=D.make_callback(env, 0.05, log))
    return {"steps": int(m.num_timesteps), "secs": time.time() - t, "pss_mb": pss()}


def m2(e31, kind):
    """攻擊者訓練（對規則或對 TL⁺）"""
    from stable_baselines3 import PPO
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    tr, _, held = D.split(FOLD)
    det = R.RuleDetector("R-down", 11, 1.0, (len(G.TS_GRID) - 1, 2)) if kind == "rule" else learned(e31)
    env = E.AttackerEnv(ds, tr, held, [det], [1.0], "O-full", seed=3301)
    env.t0_cache = P._W["cache"]
    hp = {k: v for k, v in P.HP.items() if k != "policy"}
    m = PPO("MlpPolicy", env, seed=3301, verbose=0, device="cpu", **hp)
    t = time.time()
    m.learn(STEPS)
    return {"opponent": kind, "steps": int(m.num_timesteps), "secs": time.time() - t, "pss_mb": pss()}


def m3(_):
    """規則重選之成本"""
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    tr, _, held = D.split(FOLD)
    ctx = R.contexts(held, tr[:1])
    t = time.time()
    for s, h, c in ctx:
        R.vector_counts(R.precompute(s, h, c, ("step", 1.5)))
    vec = (time.time() - t) / len(ctx)
    det = R.RuleDetector("R-down", 11, 1.0, (len(G.TS_GRID) - 1, 2))
    atk = G.ScriptedAttack("step", 1.5)
    t = time.time()
    for s, h, c in ctx:
        ep = E.new_episode(ds.get(s, h), c)
        ep.det_mode = det.det_mode
        G.run_episode(ep, det, atk)
    return {"episodes": len(ctx), "vector_secs_per_episode_all_candidates": vec,
            "closed_loop_secs_per_episode_one_candidate": (time.time() - t) / len(ctx), "pss_mb": pss()}


def guarded(n, fn, args, log):
    """開 n 個行程執行 fn；每秒看 MemAvailable，低於下限即全部終止"""
    counter = mp.Value("i", 0)
    pool = mp.Pool(n, initializer=init, initargs=(counter,))
    t = time.time()
    res = pool.starmap_async(fn, [args] * n if isinstance(args, tuple) else args)
    low, peak = meminfo("MemAvailable"), 0.0
    while not res.ready():
        time.sleep(1)
        a = meminfo("MemAvailable")
        low = min(low, a)
        tot = 0.0
        for p in mp.active_children():
            try:
                tot += pss(p.pid)
            except OSError:
                pass
        peak = max(peak, tot)
        if a < FLOOR_MB:
            pool.terminate()
            log({"ABORT": "MemAvailable", "mb": a, "workers": n})
            sys.exit(2)
    out = res.get()
    pool.close(); pool.join()
    return out, {"workers": n, "wall_secs": time.time() - t, "total_pss_peak_mb": peak, "mem_available_min_mb": low}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--e31", required=True)
    a = ap.parse_args()
    os.makedirs(a.out)
    open("/proc/self/oom_score_adj", "w").write("800")
    os.sched_setaffinity(0, {CPUS[-1]})
    f = open(os.path.join(a.out, "probe.jsonl"), "a")

    def log(d):
        d = dict(d, time=time.strftime("%F %T"))
        f.write(json.dumps(d) + "\n"); f.flush()
        print(d, flush=True)
    log({"start_mem_available_mb": meminfo("MemAvailable")})
    if meminfo("MemAvailable") < NEXT_MB:
        log({"ABORT": "start memory"}); sys.exit(2)
    for name, fn, args in (("M1", m1, (a.e31,)), ("M2-rule", m2, (a.e31, "rule")), ("M2-TLp", m2, (a.e31, "learned")), ("M3", m3, (a.e31,))):
        out, g = guarded(1, fn, args, log)
        log({"item": name, **out[0], **g})
    per = None
    for n in (1, 4, 8, 12, 14):
        avail = meminfo("MemAvailable")
        if per is not None and avail - per * n < NEXT_MB:
            log({"item": "M4", "workers": n, "skipped": "預估低於下限", "mem_available_mb": avail, "per_worker_mb": per})
            break
        out, g = guarded(n, m1, [(a.e31,)] * n, log)
        per = g["total_pss_peak_mb"] / n
        rate = [x["steps"] / x["secs"] for x in out]
        log({"item": "M4", **g, "per_worker_peak_mb": per, "steps_per_sec_min": min(rate), "steps_per_sec_max": max(rate)})
    log({"DONE": True})


if __name__ == "__main__":
    main()
