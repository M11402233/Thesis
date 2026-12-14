#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""explore_check.py — E30 §5 探索不足檢查：gain_atk ≤ ε_A 之輪，對同一 σ_D^(k−1) 另訓練攻擊者
（步數上限加倍 600k、另 2 個訓練 seed）。任一 gain_atk > ε_A →「探索不足」；皆 ≤ ε_A →「未找到」。
此訓練不加入池、不改 σ、不改 NashConv；只寫 OUT_DIR，不寫 PSRO 之輸出目錄。可中斷後以同一指令續跑
（已完成之 fold 模型沿用，同 psro._train_job）。

gain_atk（與 psro.py 同口徑，訓練 seed）：Σ_d σ_D[d]·u_atk(d, A_extra) − σ_D·B·σ_A（state 之 payoff）。
種子（執行前寫定；不與 PSRO〔s mod 100000 < 20000〕及 A-BR〔20000–29999〕重複）：
  seed = 100000·t + 40000 + 100·k + 10·f + j，j ∈ {1, 2}，f ≤ 7，k ≤ 12。
檢查 X-1（訓練前）：以 state 內既有 A_k 之模型重算 u_atk(d, A_k)，須與 state 之 payoff 相同（≤ 1e-12）。
usage: ZT_DATASET=d50ph …（同 psro.py） explore_check.py STATE_JSON OUT_DIR [--rounds 1,3] [--workers 4]"""
import argparse, json, multiprocessing as mp, os, sys, time

import psro as P

EPS_A, BR_MAX2, EXTRA = 0.01, 600_000, (1, 2)               # E30 §6、§5


def u_atk(pool, dets, atk):
    """純策略對 (d, atk) 之 u_atk（訓練 seed，各 fold 計數相加；同 psro._fill）"""
    jobs = [(d, atk, f, "train") for d in dets for f in P.FOLDS]
    res = pool.map(P._eval_job, jobs, chunksize=1)
    out = []
    for i in range(len(dets)):
        tot = {}
        for r in res[i * len(P.FOLDS):(i + 1) * len(P.FOLDS)]:
            for k, v in r.items():
                tot[k] = tot.get(k, 0) + v
        out.append(P.summarize(tot)["u_atk"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("state"); ap.add_argument("out")
    ap.add_argument("--rounds", default=None, help="逗號分隔；預設 = 全部 gain_atk ≤ ε_A 之輪")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    st = json.load(open(a.state, encoding="utf-8"))
    if st.get("payoff_split") != "train":
        sys.exit("✗ 只支援 payoff_split=train（E30）")
    low = [h["round"] for h in st["history"] if h["gain_atk"] <= EPS_A]
    rounds = low if a.rounds is None else [int(x) for x in a.rounds.split(",")]
    if not set(rounds) <= set(low):
        sys.exit(f"✗ 指定之輪須為 gain_atk ≤ {EPS_A} 之輪（{low}）")
    P.DET_KEYS = ("det_R_all", "det_n_all")
    n0 = sum(1 for x in st["A"] if x["name"].startswith("A0"))
    os.makedirs(a.out, exist_ok=True)
    t_seed = int(os.path.basename(os.path.dirname(os.path.abspath(a.state)))[1:])
    pool = mp.Pool(a.workers, initializer=P._init_worker)
    for k in rounds:
        rj = os.path.join(a.out, f"r{k}.json")
        if os.path.exists(rj):
            print(f"r{k} 已完成，略過", flush=True); continue
        h = st["history"][k - 1]
        assert h["round"] == k
        sd, sa = h["sigma_prev"]["D"], h["sigma_prev"]["A"]
        dets, anames = st["D"][:len(sd)], [x["name"] for x in st["A"][:len(sa)]]
        assert len(sa) == n0 + k - 1
        value = sum(wd * wa * st["payoff"][f"{d['name']}|{an}"]["u_atk"]
                    for d, wd in zip(dets, sd) for an, wa in zip(anames, sa) if wd and wa)
        used = [(d, w) for d, w in zip(dets, sd) if w > 0]
        Ak = st["A"][n0 + k - 1]
        got = u_atk(pool, [d for d, _ in used], Ak)
        for (d, _), u in zip(used, got):
            want = st["payoff"][f"{d['name']}|{Ak['name']}"]["u_atk"]
            if abs(u - want) > 1e-12:
                sys.exit(f"✗ X-1 r{k} {d['name']}|{Ak['name']}：重算 {u} ≠ state {want}")
        g_orig = sum(w * u for (_, w), u in zip(used, got)) - value
        if abs(max(0.0, g_orig) - h["gain_atk"]) > 1e-9:
            sys.exit(f"✗ X-1 r{k}：重算 gain_atk {g_orig} ≠ state {h['gain_atk']}")
        print(f"r{k} X-1 ✓（原 gain_atk {h['gain_atk']:.6f}）", flush=True)
        extra = []
        for j in EXTRA:
            paths = {str(f): os.path.join(a.out, f"r{k}", f"X{k}s{j}_f{f}") for f in P.FOLDS}
            jobs = [("atk", f, st["D"][:len(sd)], sd, Ak["level"], BR_MAX2, P.BR_EVERY,
                     100000 * t_seed + 40000 + 100 * k + 10 * f + j, paths[str(f)]) for f in P.FOLDS]
            t = time.time()
            pool.map(P._train_job, jobs, chunksize=1)
            atk = {"name": f"X{k}s{j}", "kind": "ppo", "level": Ak["level"], "paths": paths}
            us = u_atk(pool, [d for d, _ in used], atk)
            g = sum(w * u for (_, w), u in zip(used, us)) - value
            extra.append({"seed_index": j, "gain_atk": g, "u_atk_vs": {d["name"]: u for (d, _), u in zip(used, us)},
                          "train_secs": round(time.time() - t, 1)})
            print(f"r{k} seed {j}: gain_atk {g:.6f}（{time.time() - t:.0f} s）", flush=True)
        verdict = "探索不足" if any(x["gain_atk"] > EPS_A for x in extra) else "未找到"
        json.dump({"round": k, "eps_A": EPS_A, "br_max": BR_MAX2, "orig_gain_atk": h["gain_atk"], "extra": extra,
                   "verdict": verdict, "state": os.path.abspath(a.state)}, open(rj, "w"), ensure_ascii=False, indent=1)
        print(f"r{k}：{verdict}", flush=True)
    pool.close(); pool.join()


if __name__ == "__main__":
    main()
