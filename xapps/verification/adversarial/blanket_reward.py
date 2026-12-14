#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""blanket_reward.py — 現行偵測端獎勵下之固定策略對照（只用訓練 seed，不訓練）：D0 與「凡下限為 trusted 者一律標 low-trust、門檻不動」。
規格 E30_candidate_rebuild_spec.md §5。usage: （環境同 psro.py） blanket_reward.py OUT.json [--workers 4]"""
import argparse, json, multiprocessing as mp, os, sys

import psro as P
import rebuild_candidates as R

STAY = 4                                                     # game_core.MOVES[4] = 門檻不動


class Blanket:
    name, det_mode = "all_low_trust", "TL"

    def __call__(self, ep, j):
        m = ep.mask_th(j)
        return STAY * 3 + 1 if m[STAY * 3 + 1] else STAY * 3


def task(fold):
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    test, out = ds.files[fold], []
    for a in P.initial_attackers():
        opp = P._load(a, fold, "atk")
        for pol in ("D0", "all_low_trust"):
            tot = {}
            for f in ds.files:
                if f == test:
                    continue
                sd = ds.get(f, test)
                for cell in sd.cells_all:
                    det = E.FloorDetector() if pol == "D0" else Blanket()
                    ep = G.run_episode(E.new_episode(sd, cell), det, opp)
                    for k, v in ep.stats.items():
                        tot[k] = tot.get(k, 0) + v
            m = R.metrics([{"opponent": a["name"], "p": 1.0, "counts": tot}])
            out.append({"fold": fold, "opponent": a["name"], "policy": pol, **m, "counts": tot})
            print(fold, a["name"], pol, round(m["score"], 5), round(m["clean_nontrust"], 4), round(m["tam_nontrust"], 4), flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"拒絕覆寫 {a.out}")
    P.DET_KEYS = ("det_R_all", "det_n_all")
    with mp.Pool(a.workers, initializer=P._init_worker) as pool:
        rows = sum(pool.map(task, P.FOLDS, chunksize=1), [])
    json.dump({"post_hoc": True, "rows": rows}, open(a.out, "w"), ensure_ascii=False)
    for opp in sorted({r["opponent"] for r in rows}):
        for pol in ("D0", "all_low_trust"):
            s = [r for r in rows if r["opponent"] == opp and r["policy"] == pol]
            print("MEAN", opp, pol, *(round(sum(r[k] for r in s) / len(s), 5) for k in ("score", "score_clean_part", "score_tam_part", "clean_nontrust", "tam_nontrust")))


if __name__ == "__main__":
    main()
