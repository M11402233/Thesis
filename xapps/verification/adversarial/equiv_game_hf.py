# -*- coding: utf-8 -*-
"""equiv_game_hf.py — 加速前後之逐位等價：對固定之回合清單輸出每回合之摘要雜湊
（全部判定與規則、證據註記、全部決策點之觀測位元組、動作遮罩、reward 累計與全部計數、攻擊者紀錄與觀測）。
於舊、新程式目錄各跑一次，兩個輸出須相同。
usage: ZT_DATASET=d50ph …（同 check_game_hf） equiv_game_hf.py OUT.json [--workers n]"""
import argparse, hashlib, json, multiprocessing as mp, os, sys
import numpy as np
import game_core_hf as G
import env_kpm_game as E

DS_ = None
ATK = {"step": lambda: G.ScriptedAttack("step", 0.6), "drift": lambda: G.ScriptedAttack("drift", 0.01),
       "del4": lambda: G.ListScript("del", 4, "causal_own"), "fab3": lambda: G.ListScript("fab", 3)}


class Det:
    def __init__(self, mode, plus, seed, h):
        self.det_mode, self.obs_plus, self.name, self.h = mode, plus, f"eq_{mode}{plus}", h
        self.rng = np.random.default_rng(seed)

    def __call__(self, ep, j):
        o = ep.det_obs(j) if self.det_mode == "F" else ep.det_obs_th(j)
        m = ep.mask(j) if self.det_mode == "F" else ep.mask_th(j)
        self.h.update(o.tobytes()); self.h.update(m.tobytes())
        return int(self.rng.choice(np.flatnonzero(m)))


def task(arg):
    seed, cell, mode, plus, atk = arg
    sd = DS_.get(seed)
    h = hashlib.sha256()
    ep = G.Episode(sd, cell); ep.annotations = []
    det = Det(mode, plus, 17 * cell + len(atk), h)
    G.run_episode(ep, det, ATK[atk]())
    h.update(repr(sorted(ep.final.items())).encode())
    h.update(json.dumps(ep.annotations, sort_keys=True).encode())
    h.update(repr(sorted((k, float(v)) for k, v in ep.stats.items())).encode())
    h.update(repr([sorted(r.items()) for r in ep.atk_log]).encode())
    h.update(repr(sd.plus_norm).encode())
    return "|".join(map(str, arg)), h.hexdigest()


def main():
    global DS_
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"拒絕覆寫：{a.out}")
    DS_ = G.DataStore()
    for s in G.SEEDS:
        G.raw_seed(s)
    jobs = [(s, c, "TL", True, "step") for s in G.SEEDS for c in range(2, 9)]
    jobs += [(s, c, m, p, k) for i, s in enumerate(G.SEEDS) for c in (2 + i % 7, 8 if s == "4207" else 2 + (i + 3) % 7)
             for m, p in (("F", False), ("T", False), ("TL", False), ("T", True)) for k in ATK]
    jobs = sorted(set(jobs))
    with mp.get_context("fork").Pool(a.workers) as pool:
        res = dict(pool.map(task, jobs, chunksize=1))
    json.dump(res, open(a.out, "w"), indent=0, sort_keys=True)
    print("episodes", len(res), "digest", hashlib.sha256(json.dumps(res, sort_keys=True).encode()).hexdigest())


if __name__ == "__main__":
    main()
