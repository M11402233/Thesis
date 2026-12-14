#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""defender_pair.py — E31 防禦端配對比較（docs/thesis/E31_defender_pairing_spec.md v1）。匯入 psro／game_core_hf，不改既有檔。
usage（環境同 psro.py）:
  defender_pair.py check  OUT                              啟動前檢查 K-1、K-2、K-3、K-6
  defender_pair.py run    OUT --ref ref_round0.json [--workers 16]   階段一（訓練、驗證、選模）→ 階段二（保留 seed 評估；K-4、K-5）
  defender_pair.py report OUT                              讀 eval.json 依 §7 彙整"""
import argparse, collections, json, multiprocessing as mp, os, statistics, sys

import numpy as np
import psro as P

STAY = 4                                                     # game_core.MOVES[4] = 門檻不動
ARMS = {"O-TL": ("base", 0.0), "C-TL": ("base", 0.05), "C-TLp": ("plus", 0.05),
        "C02-TL": ("base", 0.2), "C02-TLp": ("plus", 0.2)}   # (觀測, η)
TSEEDS, FOLDS = (0, 1, 2), range(8)
DRIFT = ("drift", 0.01)
SCEN = {"drift": DRIFT, "step0.6": ("step", 0.6), "step0.8": ("step", 0.8), "clean": None}


def stop(msg):
    raise RuntimeError("✗ " + msg)


def lam_update(lam, gbar, eta):
    return max(0.0, lam + eta * gbar)


def split(fold):
    files = P._W["ds"].files
    held, val = files[fold], files[(fold + 1) % 8]
    return [f for f in files if f not in (held, val)], val, held


def pair_env_class():
    G, E = P._W["G"], P._W["E"]

    class PairEnv(E.DetectorEnv):
        """原環境 ＋ §3 限制項：乾淨決定之 c = [本決定非 trusted] − [規則版同一 (節點, 秒) 非 trusted]；r′ = r − Λ·c"""
        lam, c_sum, c_n, c_abs = 0.0, 0, 0, 0

        def step(self, action):
            ep, j = self.ep, self.j
            tam = ep.is_tampered(j)
            d0 = ep.floor_at(j, *G.FROZEN)[0]
            obs, r, done, trunc, info = super().step(action)
            if not tam:
                c = int(info["decision"] != "trusted") - int(d0 != "trusted")
                self.c_sum += c; self.c_n += 1; self.c_abs += abs(c)
                if self.lam:
                    r = r - self.lam * c
            return obs, r, done, trunc, info
    return PairEnv


def make_callback(env, eta, log):
    from stable_baselines3.common.callbacks import BaseCallback

    class Lam(BaseCallback):
        def _on_step(self):
            return True

        def _on_rollout_end(self):
            if env.c_n:
                g = env.c_sum / env.c_n
                new = lam_update(env.lam, g, eta)
                log.append([int(self.model.num_timesteps), env.lam, g, new, env.c_n])
                env.lam = new
            env.c_sum = env.c_n = env.c_abs = 0
    return Lam()


def make_model(env, seed):
    from sb3_contrib import MaskablePPO
    hp = {k: v for k, v in P.HP.items() if k != "policy"}
    return MaskablePPO("MlpPolicy", env, seed=seed, verbose=0, device="cpu", **hp)


def episode(sd, cell, det, atk):
    """同 game_core.run_episode，另逐窗收導向結果（沿用原 steer 算法）"""
    G, E = P._W["G"], P._W["E"]
    ep = E.new_episode(sd, cell) if cell is not None else G.Episode(sd, None)
    ep.det_mode, ep.obs_plus = getattr(det, "det_mode", "F"), getattr(det, "obs_plus", False)
    st = collections.Counter()
    while ep.k < sd.n:
        k = ep.k
        ep.begin(multiplier=None if atk is None else atk.multiplier(ep))
        G.B.decide_pending(ep, det)
        ep.end()
        ch, _, reg, _, decs = ep.last_steer
        h = "post" if k >= sd.t0 else "pre"
        st[h + "_win"] += 1
        st[h + "_noadm"] += not any(decs[j] == "trusted" for j in sd.nodes[k])
        if ch is not None and not np.isnan(reg):
            st[h + "_choice"] += 1; st[h + "_regret"] += reg
    return ep.stats, st


def counts(det, seed, held, atk_spec):
    """一個 seed 全部 cell（clean：一個無攻擊 episode）之計數。held 供非監督估計量之排除（held=None → 評估口徑）"""
    G, ds = P._W["G"], P._W["ds"]
    sd = ds.get(seed, held)
    atk = None if atk_spec is None else G.ScriptedAttack(*atk_spec)
    tot, nav = collections.Counter(), collections.Counter()
    for cell in ([None] if atk is None else sd.cells_all):
        s, n = episode(sd, cell, det, atk)
        for k, v in s.items():                               # 不用 Counter.update／+：保留負值（det_R）
            tot[k] += v
        for k, v in n.items():
            nav[k] += v
    return {"counts": dict(tot), "steer": dict(nav)}


def rates(c):
    t = c["counts"]
    g = lambda a, b: t.get(a, 0) / t[b] if t.get(b) else 0.0
    return {"score": g("det_R_all", "det_n_all"), "clean_rej": g("clean_rej", "clean_n"), "clean_nontrust": g("clean_nontrust", "clean_n"),
            "tam_rej": g("tam_rej", "tam_n"), "tam_nontrust": g("tam_nontrust", "tam_n")}


def learned(path, obs):
    from sb3_contrib import MaskablePPO
    return P._W["E"].LearnedDetector(MaskablePPO.load(path, device="cpu"), os.path.basename(path), "TL", obs == "plus")


def train(job):
    arm, t, fold, out = job
    obs, eta = ARMS[arm]
    d = os.path.join(out, "models", f"{arm}_t{t}_f{fold}")
    done = os.path.join(d, "sel.json")
    if os.path.exists(done):
        return
    os.makedirs(d, exist_ok=True)
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    tr, val, held = split(fold)
    # K-4：本工作開啟之 episode seed
    used, orig_get = set(), ds.get

    def logged(s, test=None):
        used.add(s)
        return orig_get(s, test)
    ds.get = logged
    try:
        seed = 100000 * t + 1000 + 10 * fold
        env = pair_env_class()(ds, tr, held, [G.ScriptedAttack(*DRIFT)], [1.0], seed=seed, det_mode="TL", obs_plus=obs == "plus")
        m = make_model(env, seed)
        log = []
        cb = make_callback(env, eta, log)
        d0 = rates(counts(E.FloorDetector(), val, held, DRIFT))
        curve = []
        while m.num_timesteps < P.BR_MAX:
            m.learn(P.BR_EVERY, reset_num_timesteps=False, callback=cb)
            step = int(m.num_timesteps)
            m.save(os.path.join(d, f"step{step}"))
            det = E.LearnedDetector(m, "val", "TL", obs == "plus")
            curve.append(dict(step=step, lam=env.lam, **rates(counts(det, val, held, DRIFT))))
    finally:
        ds.get = orig_get
    if held in used or not used <= set(tr) | {val}:
        stop(f"K-4 {d}：開啟之 seed {sorted(used)}，保留 {held}")

    def pick(v15):
        el = [c for c in curve if c["clean_rej"] <= d0["clean_rej"] and (not v15 or c["clean_nontrust"] <= d0["clean_nontrust"])]
        return max(el, key=lambda c: c["score"])["step"] if el else None      # 同分取早者
    res = {"arm": arm, "t": t, "fold": fold, "train": tr, "val": val, "held": held, "seed": seed, "eta": eta, "obs": obs,
           "D0_val": d0, "curve": curve, "selected": pick(True), "selected_v14rule": pick(False), "final": curve[-1]["step"],
           "lambda_log": log, "opened_seeds": sorted(used)}
    json.dump(res, open(done + ".tmp", "w"))
    os.replace(done + ".tmp", done)
    print("trained", arm, t, fold, "selected", res["selected"], flush=True)


def evaluate(job):
    fold, key, path, obs, ref = job
    held = P._W["ds"].files[fold]
    det = P._W["E"].FloorDetector() if path is None else learned(path, obs)
    out = {sc: counts(det, held, None, spec) for sc, spec in SCEN.items()}
    if path is None:                                         # K-5
        exp = json.load(open(ref))["by_seed"][held]["A0_drift_0.01"]
        got = out["drift"]["counts"]
        bad = {k: (got.get(k, 0), v) for k, v in exp.items() if abs(got.get(k, 0) - v) > (1e-9 if k == "atk_R" else 0)}
        if bad or not exp:
            stop(f"K-5 seed {held}：{dict(list(bad.items())[:5])}")
    print("eval", fold, key, flush=True)
    return fold, key, out


def run(a):
    jobs = [(arm, t, f, a.out) for t in TSEEDS for f in FOLDS for arm in ARMS]
    print("train jobs", len(jobs), flush=True)
    with mp.Pool(a.workers, initializer=P._init_worker) as pool:
        pool.map(train, jobs, chunksize=1)
        sels = [json.load(open(os.path.join(a.out, "models", f"{x}_t{t}_f{f}", "sel.json"))) for x, t, f, _ in jobs]
        selp = os.path.join(a.out, "selection.json")
        if not os.path.exists(selp):                         # 選模清單全部寫定後才讀保留 seed
            json.dump(sels, open(selp, "w"))
        sels = json.load(open(selp))
        print("stage 1 done (K-4 passed)", flush=True)
        todo = [(f, "D0", None, "base", a.ref) for f in FOLDS]
        for s in sels:
            d = os.path.join(a.out, "models", f"{s['arm']}_t{s['t']}_f{s['fold']}")
            for step in sorted({x for x in (s["selected"], s["final"], s["selected_v14rule"] if s["arm"] == "O-TL" else None) if x}):
                todo.append((s["fold"], f"{s['arm']}|{s['t']}|{step}", os.path.join(d, f"step{step}"), s["obs"], a.ref))
        todo.sort(key=lambda x: x[1] != "D0")                # D0（K-5）先跑
        d0 = pool.map(evaluate, todo[:8], chunksize=1)
        print("K-5 passed", flush=True)
        res = d0 + pool.map(evaluate, todo[8:], chunksize=1)
    json.dump({"post_hoc_design": True, "eval": [{"fold": f, "key": k, "scen": o} for f, k, o in res]},
              open(os.path.join(a.out, "eval.json"), "w"))
    print("DONE", len(res), flush=True)


# ---------------------------------------------------------------------------- 檢查
def check(a):
    import torch
    P._init_worker()
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    PairEnv = pair_env_class()
    drift = G.ScriptedAttack(*DRIFT)
    tr, val, held = split(0)
    # K-3
    assert lam_update(0.0, 0.5, 0.05) == 0.025 and lam_update(1.0, -0.5, 0.2) == 0.9 and lam_update(0.01, -0.5, 0.05) == 0.0
    print("K-3 passed", flush=True)
    # K-6
    for obs, dim in (("base", 74), ("plus", 178)):
        e1, e2 = (c(ds, tr, held, [drift], [1.0], seed=1000, det_mode="TL", obs_plus=obs == "plus") for c in (E.DetectorEnv, PairEnv))
        assert e1.observation_space.shape == (dim,) == e2.observation_space.shape, (obs, e1.observation_space.shape)
        seq = []
        for e, act in ((e1, STAY * 3), (e2, STAY * 3 + 1)):
            infos = []
            _, i = e.reset()
            for _ in range(2):
                infos.append((i["seed"], i["cell"]))
                done = False
                while not done:
                    o, _, done, _, _ = e.step(act if e.action_masks()[act] else STAY * 3)
                    assert o.shape == (dim,)
                _, i = e.reset()
            seq.append(infos)
        assert seq[0] == seq[1], seq
        print("K-6 passed", obs, dim, seq[0], flush=True)
    # K-2：D0 → c 全 0；全標 low-trust → ḡ 等於獨立計數
    for name in ("D0", "all_low"):
        env = PairEnv(ds, tr, held, [drift], [1.0], seed=7, det_mode="TL")
        eps = []
        _, i = env.reset()
        for _ in range(4):
            eps.append((i["seed"], i["cell"]))
            done = False
            while not done:
                act = STAY * 3 if name == "D0" else (STAY * 3 + 1 if env.action_masks()[STAY * 3 + 1] else STAY * 3)
                _, _, done, _, _ = env.step(act)
            _, i = env.reset()
        if name == "D0":
            assert env.c_n > 0 and env.c_abs == 0, (env.c_n, env.c_abs)
            print("K-2 D0: clean decisions", env.c_n, "c all zero", flush=True)
            continue

        class Blanket:
            det_mode, obs_plus = "TL", False

            def __call__(self, ep, j):
                return STAY * 3 + 1 if ep.mask_th(j)[STAY * 3 + 1] else STAY * 3
        num = den = 0
        for s, cell in eps:
            sd = ds.get(str(s), held)
            b, _ = episode(sd, cell, Blanket(), drift)
            r, _ = episode(sd, cell, E.FloorDetector(), drift)
            num += b["clean_nontrust"] - r["clean_nontrust"]
            den += b["clean_n"] - b["clean_hold"] - b["clean_absent"]
        assert (env.c_sum, env.c_n) == (num, den) and num > 0, (env.c_sum, env.c_n, num, den)
        print("K-2 all-low: gbar", env.c_sum / env.c_n, "==", num / den, flush=True)
    # K-1：Λ 恆 0 之 PairEnv 與原 DetectorEnv 短訓逐位相同
    for obs in ("base", "plus"):
        w = []
        for cls in (E.DetectorEnv, PairEnv):
            env = cls(ds, tr, held, [drift], [1.0], seed=1000, det_mode="TL", obs_plus=obs == "plus")
            m = make_model(env, 1000)
            log = []
            m.learn(20000, callback=make_callback(env, 0.0, log) if cls is PairEnv else None)
            w.append(m.policy.state_dict())
            if cls is PairEnv:
                assert log and all(x[3] == 0.0 for x in log)
        assert w[0].keys() == w[1].keys() and all(torch.equal(w[0][k], w[1][k]) for k in w[0])
        print("K-1 passed", obs, flush=True)
    # 限制項確實進入訓練（非規格檢查項；防止回呼未生效）
    env = PairEnv(ds, tr, held, [drift], [1.0], seed=1000, det_mode="TL")
    m = make_model(env, 1000)
    log = []
    m.learn(20000, callback=make_callback(env, 0.05, log))
    assert env.lam > 0 and any(x[3] > 0 for x in log), log
    print("lambda active:", [round(x[3], 4) for x in log], flush=True)
    print("ALL CHECKS PASSED", flush=True)


# ---------------------------------------------------------------------------- 彙整（§7）
def report(a):
    sels = json.load(open(os.path.join(a.out, "selection.json")))
    ev = {(r["fold"], r["key"]): r["scen"] for r in json.load(open(os.path.join(a.out, "eval.json")))["eval"]}

    def delta(fold, key, sc):
        d0 = ev[(fold, "D0")][sc]
        x = d0 if key is None else ev[(fold, key)][sc]
        r, r0 = rates(x), rates(d0)
        out = {k: 1000 * (r[k] - r0[k]) for k in ("clean_nontrust", "clean_rej", "tam_nontrust", "tam_rej")}
        kappa = (1 - r0["tam_nontrust"]) / (1 - r0["clean_nontrust"])
        out["random_flag"] = kappa * out["clean_nontrust"]
        for h in ("pre", "post"):
            for src, tag in ((x, ""), (d0, "_D0")):
                s = src["steer"]
                out[f"{h}_regret{tag}"] = s.get(h + "_regret", 0) / s[h + "_choice"] if s.get(h + "_choice") else None
                out[f"{h}_noadm{tag}"] = s.get(h + "_noadm", 0) / s[h + "_win"] if s.get(h + "_win") else None
        for src, tag in ((x, ""), (d0, "_D0")):
            c = src["counts"]
            out["lure" + tag] = c.get("lure", 0) / c["lure_opp"] if c.get("lure_opp") else None
            out["th_change" + tag] = c.get("th_changes", 0) / c["th_n"] if c.get("th_n") else None
        return out
    rows = []
    for s in sels:
        rules = [("selected", s["selected"]), ("final", s["final"])] + ([("v14rule", s["selected_v14rule"])] if s["arm"] == "O-TL" else [])
        for rule, step in rules:
            key = None if step is None else f"{s['arm']}|{s['t']}|{step}"
            for sc in SCEN:
                rows.append(dict(arm=s["arm"], t=s["t"], fold=s["fold"], held=s["held"], rule=rule, scen=sc, step=step,
                                 fallback=step is None, **delta(s["fold"], key, sc)))
    summ = {}
    for arm in ARMS:
        mine = [s for s in sels if s["arm"] == arm]
        for rule in ("selected", "final") + (("v14rule",) if arm == "O-TL" else ()):
            per = {}
            for f in FOLDS:
                x = [r for r in rows if (r["arm"], r["rule"], r["scen"], r["fold"]) == (arm, rule, "drift", f)]
                assert len(x) == 3
                b, g = (statistics.fmean(r[k] for r in x) for k in ("clean_nontrust", "tam_nontrust"))
                per[x[0]["held"]] = {"block": b, "flag": g, "random_flag": statistics.fmean(r["random_flag"] for r in x),
                                     "pass": bool(b <= 0 and g > 0), "by_t": [[r["clean_nontrust"], r["tam_nontrust"], r["fallback"]] for r in sorted(x, key=lambda r: r["t"])]}
            n = sum(v["pass"] for v in per.values())
            summ[f"{arm}|{rule}"] = {"per_seed": per, "seeds_passed": n, "achieved": n >= 7,
                                     "fallback_folds": sum(r["fallback"] for r in rows if (r["arm"], r["rule"], r["scen"]) == (arm, rule, "drift")), "of": 24}
        el = [c["clean_rej"] <= s["D0_val"]["clean_rej"] and c["clean_nontrust"] <= s["D0_val"]["clean_nontrust"] for s in mine for c in s["curve"]]
        summ[f"{arm}|checkpoints"] = {"eligible": sum(el), "of": len(el),
                                      "lambda_final": [round(s["curve"][-1]["lam"], 4) for s in mine]}
    o, c, p = (summ[f"{x}|selected"] for x in ("O-TL", "C-TL", "C-TLp"))
    both = [h for h in c["per_seed"] if c["per_seed"][h]["pass"] and p["per_seed"][h]["pass"]]
    q2diff = sum(p["per_seed"][h]["flag"] - c["per_seed"][h]["flag"] > 0 for h in both)
    summ["Q1_training_objective_helps"] = bool(c["achieved"] and not o["achieved"])
    summ["Q2_new_obs_helps"] = {"by_criterion": bool(p["achieved"] and not c["achieved"]), "both_pass_seeds": len(both),
                                "TLp_more_flag_on": q2diff, "by_paired": q2diff >= 7}
    json.dump({"rows": rows, "summary": summ}, open(os.path.join(a.out, "report.json"), "w"), indent=1)
    for k, v in summ.items():
        if isinstance(v, dict) and "per_seed" in v:
            ps = v["per_seed"].values()
            print(f"{k}: passed {v['seeds_passed']}/8 fallback {v['fallback_folds']}/24 | median block {statistics.median(x['block'] for x in ps):+.1f} "
                  f"flag {statistics.median(x['flag'] for x in ps):+.1f} random {statistics.median(x['random_flag'] for x in ps):+.1f}")
        else:
            print(k, v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "run", "report"]); ap.add_argument("out")
    ap.add_argument("--ref"); ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args()
    P.DET_KEYS = ("det_R_all", "det_n_all")
    if a.cmd == "run" and (not a.ref or os.path.exists(os.path.join(a.out, "eval.json"))):
        sys.exit("須給 --ref；eval.json 已存在則拒絕覆寫")
    if a.cmd == "report" and os.path.exists(os.path.join(a.out, "report.json")):
        sys.exit("拒絕覆寫 report.json")
    {"check": check, "run": run, "report": report}[a.cmd](a)


if __name__ == "__main__":
    main()
