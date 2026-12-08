#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""e33s2_sens.py — E33 固定對手池下之獎勵敏感度（docs/thesis/E33_reward_sensitivity_spec.md）。匯入 e33_stage2，不改既有檔。
usage: e33s2_sens.py OUT --run DIR --e31 DIR --e32 DIR [--workers N]"""
import argparse, json, multiprocessing as mp, os, statistics, sys, time

import psro as P
import e33_stage1 as S1
import e33s2_logic as L
import e33_stage2 as E2

SETTINGS = {"base": (0.3, 5.0), "b2": (0.3, 2.0), "b10": (0.3, 10.0), "l01": (0.1, 5.0), "l05": (0.5, 5.0)}   # (λ, β)


def winit(counter, e31, e32, lam, beta):
    E2.init(counter, e31, e32)
    B = P._W["G"].B                                          # det_reward 讀 game_core 之模組變數
    B.LAM, B.BETA = lam, beta


def s2_check(want):
    """S-2：經實際之 Episode.det_reward（含子類別轉呼叫）取得之獎勵值須等於該組之 (λ, -β)。"""
    from types import SimpleNamespace
    G = P._W["G"]
    got = []
    for tampered, dec in ((True, "low-trust"), (False, "rejected")):
        ep = object.__new__(G.Episode)
        ep.view, ep.k = SimpleNamespace(outside=[set()]), 0
        ep.is_tampered = lambda j, t=tampered: t
        got.append(ep.det_reward(0, dec))
    if tuple(got) != (want[0], -want[1]):
        raise RuntimeError(f"✗ S-2：det_reward 回傳 {got}，應為 {(want[0], -want[1])}")
    return got


def pool(a, g):
    lam, beta = SETTINGS[g]
    return mp.Pool(a.workers, initializer=winit, initargs=(mp.Value("i", 0), a.e31, a.e32, lam, beta))


def run(a, g, fn, jobs, label):
    t, p = time.time(), pool(a, g)
    got = p.apply(s2_check, (SETTINGS[g],))                  # 失敗即拋回主行程並停止
    print(f"[{g}] S-2 passed: det_reward = {got}", flush=True)
    S1.guarded(p, fn, jobs)
    p.close(); p.join()
    print(f"[{g} (lambda, beta)={SETTINGS[g]} {label}] {len(jobs)} jobs {time.time() - t:.0f} s", flush=True)


def eval_job(j):
    if E2.done(j["path"]):
        return
    held = P._W["ds"].files[j["fold"]]
    res, used = E2.isolated(lambda: E2.counts(E2.load_det(j["det"]), held, None, E2.load_atk(j["atk"]), False, fixed=True),
                            {held}, None, j["path"])
    S1.write(j["path"], dict(res, job=j, opened=used))


def line(a, f, t):
    return os.path.join(a.run, "lines", f"L_f{f}_t{t}")


def s1_check(a):
    ref = json.load(open(os.path.join(line(a, 0, 0), "r1", "def.json")))
    j = dict(ref["job"], path=os.path.join(a.out, "s1", "def.json"))
    run(a, "base", E2.l_job, [j], "S-1")
    got = json.load(open(j["path"]))
    strip = lambda x: [dict({k: v for k, v in c.items() if k != "cand"}, step=os.path.basename(c["cand"]["path"]),
                            lam=c["cand"]["lam"]) for c in x["curve"]]
    if strip(got) != strip(ref) or got["D0_val"] != ref["D0_val"] or os.path.basename(got["adopted"].get("path", "")) != os.path.basename(ref["adopted"].get("path", "")):
        E2.stop("S-1：重跑之第 1 輪偵測端與原紀錄不同")
    print("S-1 passed: round-1 defender job reproduced bit-identically", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--run", required=True); ap.add_argument("--e31"); ap.add_argument("--e32")
    ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args()
    a.out, a.run = os.path.abspath(a.out), os.path.abspath(a.run)
    P.DET_KEYS = ("det_R_all", "det_n_all")
    os.makedirs(a.out, exist_ok=True)
    if not os.path.exists(os.path.join(a.out, "s1", "def.json")):
        s1_check(a)
    cfg = json.load(open(os.path.join(a.run, "config.json")))
    keys = [(f, t) for f in range(8) for t in range(3)]
    for g in SETTINGS:
        jobs = {}
        for f, t in keys:
            st = json.load(open(os.path.join(line(a, f, t), "state.json")))
            r1 = json.load(open(os.path.join(line(a, f, t), "r1", "def.json")))["job"]
            jobs[f, t] = dict(r1, path=os.path.join(a.out, g, f"f{f}_t{t}", "def.json"), round=f"1_{g}",
                              history=[st["D"][0]], opps=E2.support(st["A"], st["sigma"]["A"]),
                              max=cfg["l_cap"], every=cfg["l_every"])
        run(a, g, E2.l_job, list(jobs.values()), "train")
        ev = []
        for f, t in keys:
            d = json.load(open(jobs[f, t]["path"]))["adopted"]
            idx = json.load(open(os.path.join(a.run, "eval", f"f{f}_t{t}", "index.json")))
            x = [y for y in idx["attackers"] if y["source"] == "exploit:L"]
            for atk in [None] + x:
                an = "clean" if atk is None else f"x{atk['a']}"
                ev.append({"path": os.path.join(a.out, g, f"f{f}_t{t}", f"{an}.json"), "fold": f, "det": d, "atk": atk})
        run(a, g, eval_job, ev, "eval")
    report(a, keys)


def report(a, keys):
    held, cells = {}, {}
    for f, t in keys:
        d = os.path.join(a.run, "eval", f"f{f}_t{t}")
        idx = json.load(open(os.path.join(d, "index.json")))
        held[f] = idx["held"]
        names = {"clean": "clean", **{f"x{y['a']}": y["name"] for y in idx["attackers"] if y["source"] == "exploit:L"}}
        old = lambda det, tag: json.load(open(os.path.join(d, f"{det}|{names[tag]}.json")))
        arms = {"E33_" + k: [(x["name"], p) for p, x in idx["arms"][k]["mix"]] for k in ("L", "R", "D0")}
        get = {k: (lambda tag, v=v: [(p, old(det, tag)) for det, p in v]) for k, v in arms.items()}
        for g in SETTINGS:
            get[g] = lambda tag, g=g, f=f, t=t: [(1.0, json.load(open(os.path.join(a.out, g, f"f{f}_t{t}", f"{tag}.json"))))]
        for k, fn in get.items():
            ex = {}
            for tag in names:
                for q in ("clean_rej", "clean_nontrust"):
                    ex[f"{tag}|{q}"] = (sum(p * L.ratio(r["counts"], q, "clean_n") for p, r in fn(tag))
                                        - L.ratio(old("D0", tag)["counts"], q, "clean_n"))
            E = max(sum(p * r["fixed"]["lure_all"] / r["fixed"]["n"] for p, r in fn(tag)) for tag in names if tag != "clean")
            cells[k, f, t] = (E, ex)
    out = {}
    for k in ["E33_L", "E33_R", "E33_D0"] + list(SETTINGS):
        per = {}
        for f in range(8):
            E = statistics.fmean(cells[k, f, t][0] for t in range(3))
            ex = {q: statistics.fmean(cells[k, f, t][1][q] for t in range(3)) for q in cells[k, f, 0][1]}
            per[held[f]] = {"E": E, "ok": all(v <= L.TOL for v in ex.values()), "max_excess": max(ex.values())}
        out[k] = {"mean_E": statistics.fmean(v["E"] for v in per.values()), "ok_seeds": sum(v["ok"] for v in per.values()), "per_seed": per}
        if k in SETTINGS:
            out[k]["fallback_D0"] = sum(json.load(open(os.path.join(a.out, k, f"f{f}_t{t}", "def.json")))["adopted"]["kind"] == "floor" for f, t in keys)
    for k in SETTINGS:
        out[k]["diff_vs_base"] = {s: out[k]["per_seed"][s]["E"] - out["base"]["per_seed"][s]["E"] for s in held.values()}
    S1.write(os.path.join(a.out, "sens_report.json"), out)
    for k, v in out.items():
        print(k, "mean E", round(100 * v["mean_E"], 2), "ok seeds", v["ok_seeds"], "fallback", v.get("fallback_D0", "-"), flush=True)
    print("DONE sens", flush=True)


if __name__ == "__main__":
    main()
