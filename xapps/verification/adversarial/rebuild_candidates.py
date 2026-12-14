#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""rebuild_candidates.py — 以原 _train_job 重訓偵測端最佳回應、保存每個存檔點，核對原紀錄後補算偵測量。
規格 docs/thesis/E30_candidate_rebuild_spec.md（事後診斷；只用訓練 seed）。
usage: ZT_DATASET=d50ph …（同 psro.py） rebuild_candidates.py OUTDIR TAG=STATE_DIR [TAG=STATE_DIR …] [--workers 16]"""
import argparse, csv, glob, json, multiprocessing as mp, os, sys

import psro as P

TOL = 1e-12
P.DET_KEYS = ("det_R_all", "det_n_all")                      # 同 main() 於 --payoff-split train（fork 前設定）


def stop(msg):
    raise RuntimeError("✗ " + msg)                           # 行程池內須用一般例外


def discover(sources):
    """原紀錄 → 工作（同一種子且有效對手皆為腳本且相同者合併）"""
    jobs = {}
    for tag, sdir in sources:
        st = json.load(open(os.path.join(sdir, "state.json")))
        for c in sorted(glob.glob(os.path.join(sdir, "models", "r*", "D*_curve.json"))):
            j = json.load(open(c))
            r = int(os.path.basename(os.path.dirname(c))[1:])
            pool = [a for a in st["A"] if a["name"] in j["opponents"]]
            if [a["name"] for a in pool] != j["opponents"]:
                stop(f"{c} 對手清單無法對應")
            used = [a for a, p in zip(pool, j["sigma"]) if p > 0]
            scripted = all(a["kind"] == "scripted" for a in used)
            key = (j["seed"], j["fold"], tuple(j["opponents"]), tuple(j["sigma"])) + (() if scripted else (sdir,))
            job = jobs.setdefault(key, {"fold": j["fold"], "round": r, "seed": j["seed"], "pool": pool, "sigma": j["sigma"],
                                        "det_mode": j["det_mode"], "level": os.path.basename(os.path.dirname(sdir)), "orig": []})
            job["orig"].append({"tag": tag, "curve": c})
    out = list(jobs.values())
    for job in out:
        job["name"] = "+".join(o["tag"] for o in job["orig"]) + f"_r{job['round']}_f{job['fold']}"
    return out


def train(args):
    job, outdir = args
    path = os.path.join(outdir, "models", job["name"], "D")
    done = path + "_curve.json"
    orig_val = P._val_score

    def val_and_save(role, model, *a, **k):
        res = orig_val(role, model, *a, **k)
        if model is not None:
            model.save(f"{path}_step{int(model.num_timesteps)}")
        return res
    if not os.path.exists(done):
        if glob.glob(path + "*"):
            stop(f"{path} 有未完成之殘留；請換新目錄")
        P._val_score = val_and_save
        try:
            P._train_job(("det", job["fold"], job["pool"], job["sigma"], job["level"], P.BR_MAX, P.BR_EVERY,
                          job["seed"], path, job["det_mode"], "base", 0.0))
        finally:
            P._val_score = orig_val
    new = json.load(open(done))
    check(job, new, path)
    print("trained+checked", job["name"], flush=True)
    return job["name"]


def check(job, new, path):
    from sb3_contrib import MaskablePPO
    import torch
    for o in job["orig"]:
        old = json.load(open(o["curve"]))
        if len(old["curve"]) != len(new["curve"]):
            stop(f"R-1 {o['curve']} 存檔數不同")
        for a, b in zip(old["curve"], new["curve"]):
            if a[0] != b[0] or any(abs(x - y) > TOL for x, y in zip(a[1:], b[1:])):
                stop(f"R-1 {o['curve']}：原 {a} 重建 {b}")
        # R-2：原選擇規則套於重建紀錄
        v15 = "nontrust_tol" in old
        elig = [c for c in new["curve"] if c[2] <= new["frr_cap_F"] and (not v15 or c[3] <= new["nontrust_cap_D0"] + old["nontrust_tol"])]
        best = max(elig, key=lambda c: c[1])[0] if elig else None          # max 取第一個（同分取較早者）
        if best != old["best_step"]:
            stop(f"R-2 {o['curve']}：原選 {old['best_step']} 重建選 {best}")
        z = o["curve"][:-len("_curve.json")] + ".zip"
        if (best is None) != (not os.path.exists(z)):
            stop(f"R-2 {z} 存在與否不符")
        if best is not None:
            p = MaskablePPO.load(z, device="cpu").policy.state_dict()
            q = MaskablePPO.load(f"{path}_step{best}", device="cpu").policy.state_dict()
            if p.keys() != q.keys() or any(not torch.equal(p[k], q[k]) for k in p):
                stop(f"R-2 {z} 權重與重建不同")


def counts(model, job):
    """各對手於該 fold 訓練 seed 之完整計數（口徑同 psro._val_score）"""
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    test = ds.files[job["fold"]]
    keep = [i for i, p in enumerate(job["sigma"]) if p > 0]
    s = sum(job["sigma"][i] for i in keep)
    out = []
    for i in keep:
        opp = P._load(job["pool"][i], job["fold"], "atk")
        tot = {}
        for f in ds.files:
            if f == test:
                continue
            sd = ds.get(f, test)
            for cell in sd.cells_all:
                det = E.FloorDetector() if model is None else E.LearnedDetector(model, "val", job["det_mode"], False)
                ep = G.run_episode(E.new_episode(sd, cell), det, opp)
                for k, v in ep.stats.items():
                    tot[k] = tot.get(k, 0) + v
        out.append({"opponent": job["pool"][i]["name"], "p": job["sigma"][i] / s, "counts": tot})
    return out


def metrics(rows):
    """依 σ 加權之比率；score 分解為乾淨項與竄改項"""
    G = P._W["G"]
    B = G.B if hasattr(G, "B") else __import__("game_core")
    m = dict.fromkeys(("score", "score_clean_part", "clean_nontrust", "clean_rej", "tam_nontrust", "tam_rej"), 0.0)
    for r in rows:
        t, p = r["counts"], r["p"]
        g = lambda k: t.get(k, 0)
        d = lambda a, b: g(a) / g(b) if g(b) else 0.0
        m["score"] += p * d("det_R_all", "det_n_all")
        part = B.MU * g("dc_clean_trusted") - B.MU * (g("dc_clean_low-trust") + g("dc_clean_abstain")) - B.BETA * g("dc_clean_rejected")
        m["score_clean_part"] += p * (part / g("det_n_all") if g("det_n_all") else 0.0)
        for k in ("clean", "tam"):
            m[k + "_nontrust"] += p * d(k + "_nontrust", k + "_n")
            m[k + "_rej"] += p * d(k + "_rej", k + "_n")
    m["score_tam_part"] = m["score"] - m["score_clean_part"]
    return m


def evaluate(args):
    job, step, outdir = args
    path = os.path.join(outdir, "models", job["name"], "D")
    new = json.load(open(path + "_curve.json"))
    if step is None:
        rows = counts(None, job)
    else:
        from sb3_contrib import MaskablePPO
        rows = counts(MaskablePPO.load(f"{path}_step{step}", device="cpu"), job)
    m = metrics(rows)
    if step is None:
        if abs(m["clean_rej"] - new["frr_cap_F"]) > TOL or abs(m["clean_nontrust"] - new["nontrust_cap_D0"]) > TOL:
            stop(f"R-3 {job['name']} D0")
    else:
        rec = [c for c in new["curve"] if c[0] == step][0]
        for k, want in zip(("score", "clean_rej", "clean_nontrust"), rec[1:]):
            if abs(m[k] - want) > TOL:
                stop(f"R-3 {job['name']} step {step} {k}：{m[k]} ≠ {want}")
    print("eval", job["name"], step, flush=True)
    return job["name"], step, m, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("sources", nargs="+"); ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "candidates.json")):
        sys.exit("拒絕覆寫 candidates.json")
    jobs = discover([s.split("=", 1) for s in a.sources])
    print("jobs", len(jobs), "records", sum(len(j["orig"]) for j in jobs), flush=True)
    with mp.Pool(a.workers, initializer=P._init_worker) as pool:
        pool.map(train, [(j, a.out) for j in jobs], chunksize=1)
        print("R-1 R-2 passed", flush=True)
        todo = []
        for j in jobs:
            c = json.load(open(os.path.join(a.out, "models", j["name"], "D_curve.json")))
            todo += [(j, s, a.out) for s in [None] + [x[0] for x in c["curve"]]]
        res = {(n, s): (m, rows) for n, s, m, rows in pool.map(evaluate, todo, chunksize=1)}
    print("R-3 passed", flush=True)
    out = []
    for j in jobs:
        d0 = res[(j["name"], None)][0]
        for o in j["orig"]:
            old = json.load(open(o["curve"]))
            v15 = "nontrust_tol" in old
            for c in old["curve"]:
                m, rows = res[(j["name"], c[0])]
                rej_over = m["clean_rej"] > d0["clean_rej"]
                nt_over = m["clean_nontrust"] > d0["clean_nontrust"]
                if c[0] == old["best_step"]:
                    status = "selected"
                elif rej_over or (v15 and nt_over):
                    status = "ineligible:" + "+".join(([] if not rej_over else ["rejected"]) + ([] if not (v15 and nt_over) else ["nontrust"]))
                else:
                    status = "eligible_lower_score"
                out.append({"run": o["tag"], "round": j["round"], "fold": j["fold"], "step": c[0], "status": status,
                            "extra_flag_per1000_tampered": 1000 * (m["tam_nontrust"] - d0["tam_nontrust"]),
                            "extra_reject_per1000_tampered": 1000 * (m["tam_rej"] - d0["tam_rej"]),
                            "extra_blocked_per1000_clean": 1000 * (m["clean_nontrust"] - d0["clean_nontrust"]),
                            "extra_reject_per1000_clean": 1000 * (m["clean_rej"] - d0["clean_rej"]),
                            "score_minus_D0": m["score"] - d0["score"],
                            "d_score_clean_part": m["score_clean_part"] - d0["score_clean_part"],
                            "d_score_tam_part": m["score_tam_part"] - d0["score_tam_part"],
                            "model": m, "D0": d0, "by_opponent": rows, "D0_by_opponent": res[(j["name"], None)][1]})
    json.dump({"post_hoc": True, "checks": ["R-1", "R-2", "R-3"], "rows": out}, open(os.path.join(a.out, "candidates.json"), "w"), ensure_ascii=False)
    keys = [k for k in out[0] if k not in ("model", "D0", "by_opponent", "D0_by_opponent")]
    flat = ("tam_nontrust", "clean_nontrust", "tam_rej", "clean_rej")
    with open(os.path.join(a.out, "candidates.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(keys + [f"model_{k}" for k in flat] + [f"D0_{k}" for k in flat])
        for r in out:
            w.writerow([r[k] for k in keys] + [r["model"][k] for k in flat] + [r["D0"][k] for k in flat])
    print("DONE rows", len(out))


if __name__ == "__main__":
    main()
