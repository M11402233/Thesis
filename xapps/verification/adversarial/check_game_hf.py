# -*- coding: utf-8 -*-
"""check_game_hf.py — D-50PH 賽局接入之檢查（game_port_d50ph_refs.md §3、E30 §2b C-1、C-6～C-9）。任一不過即停。
usage: ZT_DATASET=d50ph ZT_DELAY_SOURCE=percell_uemed ZT_FUSION_ORDER=severity ZT_HF_FUSION=… [ZT_HF_ANCHOR=…]
       check_game_hf.py OUT.json [--seeds 4200,…] [--cells 2,…] [--workers n]"""
import argparse, collections, json, multiprocessing as mp, os, sys
import numpy as np
import game_core_hf as G
import env_kpm_game as E
import ho_fusion_v2 as V
import ho_fusion_v21 as W

N, MID = G.N, G.N // 2
DS_ = None
DELAY = [G.ScriptedAttack("step", 0.60), G.ScriptedAttack("step", 0.80), G.ScriptedAttack("drift", 0.01)]
LISTS = [G.ListScript("del", 1, "fixed"), G.ListScript("del", 4, "fixed"), G.ListScript("del", 1, "causal_own"),
         G.ListScript("del", 4, "causal_own"), G.ListScript("fab", 1), G.ListScript("fab", 3)]


def need(c, msg):
    if not c:
        raise AssertionError(msg)


class RandomDet:
    def __init__(self, mode, seed):
        self.det_mode, self.rng, self.name = mode, np.random.default_rng(seed), f"rand_{mode}_{seed}"

    def __call__(self, ep, j):
        m = ep.mask(j) if self.det_mode == "F" else ep.mask_th(j)
        return int(self.rng.choice(np.flatnonzero(m)))


class FrozenT:
    det_mode, name = "T", "frozen_T"

    def __call__(self, ep, j):
        return 4


class RandAtk:
    """隨機乘數序列（與學習型 delay 攻擊者同介面）。"""

    def __init__(self, seed):
        self.rng, self.name, self.hist = np.random.default_rng(seed), f"randdelay_{seed}", {}

    def t0(self, ep):
        return ep.sd.t0

    def multiplier(self, ep):
        if ep.k < MID:
            return None
        self.hist[ep.k] = float(self.rng.uniform(0.5, 1.5))
        return self.hist[ep.k]


def canon(a):
    return json.dumps(sorted(a, key=lambda x: (x["window"], x["node"])), sort_keys=True)


def reference(sd, D):
    keys = ("window", "node", "verdict", "usage", "why", "held", "own_decision", "published_at_window")
    return [{k: a[k] for k in keys} for a in W.run_seed_v21(D, sd.scale, sd.base, sd.init)]


def episode(sd, cell, det, atk):
    ep = G.Episode(sd, cell)
    ep.annotations = []
    G.run_episode(ep, det, atk)
    return ep


def equal_annotations(sd, cell, atk, tag):
    ep = episode(sd, cell, E.FloorDetector(), atk)
    D = dict(ep.view.D)
    if isinstance(atk, RandAtk) or isinstance(atk, G.ScriptedAttack):
        mult = {k: (atk.hist[k] if isinstance(atk, RandAtk) else atk.multiplier(type("P", (), {"k": k, "sd": sd})())) for k in range(MID, N)}
        si = dict(D["si"])
        for k, m in mult.items():
            if cell in si[k]:
                si[k] = dict(si[k]); si[k][cell] = {i: (None if v is None else v * m) for i, v in si[k][cell].items()}
        D["si"] = si
    ref = reference(sd, D)
    need(canon(ep.annotations) == canon(ref), f"{tag} seed {sd.seed} cell {cell} {getattr(atk, 'name', 'clean')}：註記不同")
    return ep, len(ref)


def no_admit(ep):
    """G-3：hold／located 之 (窗, 節點) 沒有任何一筆最終為 trusted。回傳受檢筆數。"""
    n = 0
    for k in range(N):
        for j in ep.view.hold[k] | ep.view.located[k]:
            d = ep.final.get((k, j))
            if d is None:
                continue
            n += 1
            need(d[0] != "trusted", f"G-3：窗 {k} 節點 {j} 被准入（{d}）")
    return n


def hold_set(ep):
    return frozenset(key for key, d in ep.final.items() if d[0] == "hold")


def check_stats(ep):
    s = ep.stats
    tot = sum(v for k, v in s.items() if k.startswith("dc_"))
    need(tot == s["det_n_all"] == sum(len(x) for x in ep.sd.nodes), f"C-6：{tot} {s['det_n_all']}")
    for g in ("tam", "clean"):
        need(sum(v for k, v in s.items() if k.startswith(f"dc_{g}_")) == s[f"{g}_n"], "C-6：分組")
    run_total = sum(int(k.split("_")[1]) * v for k, v in s.items() if k.startswith("holdrun_"))
    need(run_total == s["tam_hold"] + s["clean_hold"], f"hold 連續長度合計 {run_total} ≠ hold 筆數")


def task(arg):
    seed, cells, seed_i = arg
    sd = DS_.get(seed)
    c = collections.Counter()
    # G-0
    ref = [{k: a[k] for k in ("window", "node", "verdict", "usage", "why", "held", "own_decision", "published_at_window")}
           for a in W.run_seed_v21(sd.clean.D, sd.scale, sd.base, sd.init)]
    if G.FUSION == "v2":
        v2 = [{k: a[k] for k in ref[0]} for a in V.run_seed_v2(sd.clean.D, sd.scale, sd.base)]
        need(canon(v2) == canon(ref), "G-0：init = {} 之 v21 ≠ v2")
    outside = [(a["window"], a["node"]) for a in ref if a["node"] not in sd.clean.members_sampled[a["window"]]]
    need(not outside, f"G-0／§2b：乾淨註記含評估集合外節點 {outside[:5]}（共 {len(outside)}）")
    ep = G.Episode(sd, None); ep.annotations = []; G.run_episode(ep, E.FloorDetector())
    need(canon(ep.annotations) == canon(ref), f"G-0 seed {seed}：註記不同")
    check_stats(ep)
    c["G0_records"] += len(ref); c["G0_hold"] += ep.stats["clean_hold"]; c["G0_delayed_windows"] += ep.stats["win_delayed"]
    for cell in cells:
        for t, atk in enumerate(DELAY + [RandAtk(1000 * seed_i + cell)]):
            ep, n = equal_annotations(sd, cell, atk, "G-1")
            c["G1_records"] += n; c["G1_tampered"] += ep.stats["tam_n"]; check_stats(ep)
        for sc in LISTS:
            ep, n = equal_annotations(sd, cell, sc, "G-2")
            c["G2_records"] += n; c["G2_edited_windows"] += len(ep.view.edited); c["G2_absent"] += ep.stats["tam_absent"] + ep.stats["clean_absent"]
            check_stats(ep); c["G3_checked"] += no_admit(ep)
        # C-1、G-3、C-7、C-9
        atks = [DELAY[0], LISTS[1]]
        pay = {}
        for a_i, atk in enumerate(atks):
            f = episode(sd, cell, E.FloorDetector(), atk)
            t = episode(sd, cell, FrozenT(), atk)
            need({k: v[:2] for k, v in f.final.items()} == {k: v[:2] for k, v in t.final.items()} and canon(f.annotations) == canon(t.annotations), "C-1：T 恆凍結 ≠ F")
            c["C1_nodes"] += len(f.final)
            eps = [f] + [episode(sd, cell, RandomDet(m, 7 * cell + a_i), atk) for m in ("F", "T", "TL")]
            for x in eps:
                check_stats(x); c["G3_checked"] += no_admit(x)
                need(hold_set(x) == hold_set(f), "C-7：hold 集合隨偵測端改變")
            c["C7_hold"] += len(hold_set(f))
            for d_i, x in enumerate(eps):
                s = x.stats
                pay[(d_i, a_i)] = (s["det_R_all"] / s["det_n_all"], (s["det_R_all"] - G.BETA * (s["tam_hold"] + s["clean_hold"])) / s["det_n_all"])
        for d in range(1, 4):
            for a_i in range(2):
                diff = (pay[(d, a_i)][0] - pay[(0, a_i)][0]) - (pay[(d, a_i)][1] - pay[(0, a_i)][1])
                need(abs(diff) < 1e-9, f"C-9：{diff}")
                c["C9_pairs"] += 1
        # C-8
        for level in E.OBS_LEVELS:
            ep = E.new_episode(sd, cell); ra = RandAtk(5 * cell)
            det = RandomDet("F", cell)
            while ep.k < N:
                if ep.k >= MID:
                    base = E.attacker_obs(ep, level)
                    saved = []
                    for r in ep.atk_log[-G.K_HIST:]:
                        if r["pub"] >= ep.k:
                            saved.append((r, r["decision"], r["selected"], r["lured"]))
                            r["decision"] = "trusted" if r["decision"] != "trusted" else "rejected"
                            r["selected"] = not r["selected"]; r["lured"] = not r["lured"]
                    need(np.array_equal(base, E.attacker_obs(ep, level)), f"C-8：未發布判定影響觀測 窗 {ep.k}")
                    c["C8_unpublished_perturbed"] += len(saved)
                    for r, d, s_, l in saved:
                        r["decision"], r["selected"], r["lured"] = d, s_, l
                    need(base.shape == (E.attacker_obs_dim(level),), "觀測維度")
                    m = ra.multiplier(ep)
                    ep.a_prev, ep.a_hist[ep.k] = m, m
                    G.step_window(ep, det, m)
                else:
                    G.step_window(ep, det)
    return seed, dict(c)


def gym_smoke(seeds):
    """兩個 gym 環境以隨機動作跑完整 episode（含名單腳本攻擊於偵測端之攻擊者池）。"""
    test = seeds[-1]
    train = [s for s in seeds if s != test] or seeds
    out = {}
    for mode in ("F", "T", "TL"):
        env = E.DetectorEnv(DS_, train, test, [DELAY[0], LISTS[2]], [0.5, 0.5], seed=1, det_mode=mode)
        rng = np.random.default_rng(0)
        for ep_i in range(3):
            obs, info = env.reset(seed=ep_i)
            done, steps = False, 0
            while not done:
                need(env.observation_space.contains(obs), "obs 超出空間")
                obs, r, done, _, _ = env.step(int(rng.choice(np.flatnonzero(env.action_masks()))))
                steps += 1
            out[f"det_{mode}_{ep_i}"] = dict(steps=steps, attacker=info["attacker"])
    for level in E.OBS_LEVELS:
        env = E.AttackerEnv(DS_, train, test, [E.FloorDetector()], [1.0], level, seed=1)
        env.t0_cache = G.T0Cache()
        for ep_i in range(3):
            obs, _ = env.reset(seed=ep_i)
            done, steps = False, 0
            while not done:
                need(env.observation_space.contains(obs), "obs 超出空間")
                obs, r, done, _, _ = env.step(env.action_space.sample()); steps += 1
            out[f"atk_{level}_{ep_i}"] = dict(steps=steps)
    return out


def main():
    global DS_
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--seeds", default=",".join(G.SEEDS)); ap.add_argument("--cells", default="2,3,4,5,6,7,8"); ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"拒絕覆寫：{a.out}")
    seeds, cells = a.seeds.split(","), [int(x) for x in a.cells.split(",")]
    DS_ = G.DataStore()
    for s in G.SEEDS:
        G.raw_seed(s)
    res = {"fusion": G.FUSION, "seeds": {}, "total": collections.Counter()}
    with mp.get_context("fork").Pool(a.workers) as pool:
        for s, c in pool.imap_unordered(task, [(s, cells, i) for i, s in enumerate(seeds)]):
            res["seeds"][s] = c; res["total"].update(c); print("ok", s, c, flush=True)
    res["gym"] = gym_smoke(seeds)
    t = res["total"]
    vac = [k for k in ("G0_records", "G1_records", "G1_tampered", "G2_records", "G2_edited_windows", "G3_checked", "C1_nodes", "C7_hold", "C8_unpublished_perturbed", "C9_pairs") if not t[k]]
    res["vacuous"] = vac
    res["all_pass"] = not vac
    json.dump(res, open(a.out, "w"), indent=1, sort_keys=True)
    print("TOTAL", dict(t), "vacuous", vac, "ALL", res["all_pass"])


if __name__ == "__main__":
    main()
