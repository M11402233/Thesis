#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""eval_candidates.py — 已存檔之偵測端候選：驗證口徑（訓練 seed、同一對手混合）下，相對規則版 D0 之
「多抓」（每 1,000 份竄改上報多標記幾份）與「多擋」（每 1,000 份乾淨上報多不准入幾份）。只評估、不訓練。
事後分析（看過第一組結果後新增）。口徑同 psro._val_score：各對手之比率依 σ 加權。
檢查 E-1：重算之 (score, 乾淨 rejected[, 乾淨不准入]) 須等於 curve.json 於 best_step 之紀錄（≤ 1e-12），否則停。
usage: ZT_DATASET=d50ph …（同 psro.py） eval_candidates.py OUT.json STATE_DIR [STATE_DIR …] [--workers 4]"""
import argparse, glob, json, multiprocessing as mp, os, sys

import psro as P


def stats_for(model, fold, opps, probs, det_mode):
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    test = ds.files[fold]
    out = {"score": 0.0, "clean_rej": 0.0, "clean_nontrust": 0.0, "tam_nontrust": 0.0, "tam_rej": 0.0}
    for opp, p in zip(opps, probs):
        tot = {}
        for f in ds.files:
            if f == test:
                continue
            sd = ds.get(f, test)
            for cell in sd.cells_all:
                det = E.FloorDetector() if model is None else E.LearnedDetector(model, "val", det_mode, False)
                ep = G.run_episode(E.new_episode(sd, cell), det, opp)
                for k in ("det_R_all", "det_n_all", "clean_rej", "clean_n", "clean_nontrust", "tam_rej", "tam_n", "tam_nontrust"):
                    tot[k] = tot.get(k, 0) + ep.stats[k]
        r = lambda a, b: tot[a] / tot[b] if tot[b] else 0.0
        out["score"] += p * r("det_R_all", "det_n_all")
        out["clean_rej"] += p * r("clean_rej", "clean_n")
        out["clean_nontrust"] += p * r("clean_nontrust", "clean_n")
        out["tam_nontrust"] += p * r("tam_nontrust", "tam_n")
        out["tam_rej"] += p * r("tam_rej", "tam_n")
    return out


def task(job):
    sdir, curve = job
    j = json.load(open(curve))
    st = json.load(open(os.path.join(sdir, "state.json")))
    fold, k = j["fold"], int(os.path.basename(os.path.dirname(curve))[1:])
    pool = [a for a in st["A"] if a["name"] in j["opponents"]]
    assert [a["name"] for a in pool] == j["opponents"]
    keep = [i for i, p in enumerate(j["sigma"]) if p > 0]
    opps = [P._load(pool[i], fold, "atk") for i in keep]
    probs = [j["sigma"][i] for i in keep]
    probs = [p / sum(probs) for p in probs]
    path = curve[:-len("_curve.json")] + ".zip"
    from sb3_contrib import MaskablePPO
    mode = j["det_mode"]
    m = stats_for(MaskablePPO.load(path, device="cpu"), fold, opps, probs, mode)
    d0 = stats_for(None, fold, opps, probs, "F")
    rec = [c for c in j["curve"] if c[0] == j["best_step"]][0]
    pairs = [("score", rec[1]), ("clean_rej", rec[2])] + ([("clean_nontrust", rec[3])] if len(rec) > 3 else [])
    for key, want in pairs:
        if abs(m[key] - want) > 1e-12:
            raise SystemExit(f"✗ E-1 {curve} {key}：重算 {m[key]} ≠ 紀錄 {want}")
    row = {"run": sdir, "round": k, "fold": fold, "step": j["best_step"], "model": m, "D0": d0,
           "extra_flag_per1000_tampered": 1000 * (m["tam_nontrust"] - d0["tam_nontrust"]),
           "extra_blocked_per1000_clean": 1000 * (m["clean_nontrust"] - d0["clean_nontrust"]),
           "score_minus_D0": m["score"] - d0["score"], "opponents": j["opponents"], "sigma": j["sigma"]}
    print(f"{os.path.basename(os.path.dirname(os.path.dirname(sdir)))}/{os.path.basename(sdir)} r{k} f{fold} "
          f"多抓 {row['extra_flag_per1000_tampered']:+.1f}／1000 多擋 {row['extra_blocked_per1000_clean']:+.1f}／1000", flush=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("dirs", nargs="+"); ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"拒絕覆寫 {a.out}")
    jobs = [(d, c) for d in a.dirs for c in sorted(glob.glob(os.path.join(d, "models", "r*", "D*_curve.json")))
            if os.path.exists(c[:-len("_curve.json")] + ".zip")]
    print("jobs", len(jobs), flush=True)
    with mp.Pool(a.workers, initializer=P._init_worker) as pool:
        rows = pool.map(task, jobs, chunksize=1)
    json.dump({"post_hoc": True, "check_E1": "passed", "rows": rows}, open(a.out, "w"), ensure_ascii=False, indent=1)
    print("DONE", len(rows))


if __name__ == "__main__":
    main()
