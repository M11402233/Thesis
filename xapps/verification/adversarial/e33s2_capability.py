#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""e33s2_capability.py — 腳本攻擊與學習型攻擊者之能力範圍對照（事後分析，2026-12-08；只用開發 seed 4200–4207）。
學習型攻擊者之乘數限於 [A_MIN, A_MAX]、每個上報窗至多變 DELTA；腳本漂移不受此限。本腳本：
 (1) 彙整既有 out_run/eval 之各攻擊者結果（不重算）；
 (2) 重放「限制在同一能力範圍」之腳本攻擊（capped）。不改任何既有檔、門檻或模型。
檢查：C-1 未限制之腳本攻擊重放須與既有輸出逐位相同；C-2 由逐檔重算之利用者誘導率（3 個取高、3 個 t 平均）須等於 report.json 之對應欄。
兩種分母分欄（2026-12-08 使用者同意之 C-2 修正）：lure = 誘導機會窗（lure/lure_opp ↔ E_own；主欄 E 另限共同窗，腳本攻擊無共同窗可算）；lure_all = 全部固定評估窗（↔ E_all_stealth）。
--reuse：不重放，只自既有 OUT 之重放檔彙整。
usage: e33s2_capability.py OUT --run DIR --e31 DIR --e32 DIR [--workers N] [--reuse]     無 --reuse 而輸出目錄已存在則停"""
import argparse, json, multiprocessing as mp, os, statistics as st, sys

import psro as P
import e33_stage1 as S1
import e33s2_logic as L
import e33_stage2 as E2

ARMS = ("D0", "L", "R")
KEYS = [(f, t) for f in range(8) for t in range(3)]


class Capped:
    """腳本攻擊之目標乘數，經與 LearnedAttacker 相同之限速與上下限"""

    def __init__(self, base):
        self.base, self.name = base, "capped_" + base.name

    def t0(self, ep):
        return ep.sd.t0

    def multiplier(self, ep):
        G = P._W["G"]
        if ep.k < ep.sd.t0 or ep.atk not in ep.sd.windows[ep.k][1]:
            return None
        want = self.base.multiplier(ep)
        if want is None:                                    # 不規則攻擊之未作用窗
            want = 1.0
        prev = getattr(ep, "_cap_prev", 1.0)
        a = min(max(prev + min(max(want - prev, -G.DELTA), G.DELTA), G.A_MIN), G.A_MAX)
        ep._cap_prev = a
        return a


def job(j):
    if E2.done(j["path"]):
        return
    held = P._W["ds"].files[j["fold"]]

    def fn():
        atk = E2.load_atk(j["atk"])
        if j["capped"]:
            atk = Capped(atk)
        return E2.counts(E2.load_det(j["det"]), held, None, atk, False, fixed=True)

    res, used = E2.isolated(fn, {held}, None, j["path"])
    S1.write(j["path"], dict(res, job=j, opened=used))


def run(a, jobs):
    pool = mp.Pool(a.workers, initializer=E2.init, initargs=(mp.Value("i", 0), a.e31, a.e32))
    S1.guarded(pool, job, jobs)
    pool.close(); pool.join()


def idx_of(a, f, t):
    return json.load(open(os.path.join(a.run, "eval", f"f{f}_t{t}", "index.json")))


def stats(res):
    """res = [(機率, 單檔結果)] → 誘導率、乘數幅度、被拒比例（依混合加權）"""
    w = lambda f: sum(p * f(r) for p, r in res)
    return {"lure": w(lambda r: r["counts"]["lure"] / r["counts"]["lure_opp"]),
            "lure_all": w(lambda r: r["fixed"]["lure_all"] / r["fixed"]["n"]),
            "mult": w(lambda r: 1 + r["counts"]["f_sum"] / r["counts"]["f_n"]),
            "dev": w(lambda r: r["counts"]["f_abs"] / r["counts"]["f_n"]),
            "rej": w(lambda r: r["counts"]["tam_rej"] / r["counts"]["tam_n"]),
            "nontrust": w(lambda r: r["counts"]["tam_nontrust"] / r["counts"]["tam_n"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--run", required=True); ap.add_argument("--e31"); ap.add_argument("--e32")
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--reuse", action="store_true")
    a = ap.parse_args()
    a.out, a.run = os.path.abspath(a.out), os.path.abspath(a.run)
    if os.path.exists(a.out) != a.reuse:
        sys.exit(("無可重用之輸出目錄：" if a.reuse else "輸出目錄已存在：") + a.out)
    P.DET_KEYS = ("det_R_all", "det_n_all")
    os.makedirs(a.out, exist_ok=a.reuse)
    idx = {k: idx_of(a, *k) for k in KEYS}
    old = lambda f, t, det, atk: json.load(open(os.path.join(a.run, "eval", f"f{f}_t{t}", f"{det}|{atk}.json")))
    scripted = [x for x in idx[0, 0]["attackers"] if x["kind"] == "scripted"]

    # C-1：未限制之重放（每個 fold 取 t=0、三個臂之第一個混合成分）
    c1 = []
    for f in range(8):
        for arm in ARMS:
            det = idx[f, 0]["arms"][arm]["mix"][0][1]
            for x in scripted:
                c1.append({"path": os.path.join(a.out, "c1", f"f{f}", f"{det['name']}|{x['name']}.json"),
                           "fold": f, "det": det, "atk": x, "capped": False})
    if not a.reuse:
        run(a, c1)
    for j in c1:
        got, ref = json.load(open(j["path"])), old(j["fold"], 0, j["det"]["name"], j["atk"]["name"])
        if any(got[k] != ref[k] for k in ("counts", "fixed", "steer")):
            E2.stop(f"C-1：{j['path']} 與既有輸出不同")
    print(f"C-1 passed: {len(c1)} uncapped replays bit-identical", flush=True)

    # 限制版重放
    jobs = {}
    for f, t in KEYS:
        for arm in ARMS:
            if arm == "D0" and t:
                continue
            for _, det in idx[f, t]["arms"][arm]["mix"]:
                for x in scripted:
                    p = os.path.join(a.out, "capped", f"f{f}_t{t}", f"{det['name']}|{x['name']}.json")
                    jobs[p] = {"path": p, "fold": f, "det": det, "atk": x, "capped": True}
    if not a.reuse:
        run(a, list(jobs.values()))
    cap = lambda f, t, det, atk: json.load(open(os.path.join(a.out, "capped", f"f{f}_t{0 if det == 'D0' else t}", f"{det}|{atk}.json")))

    # 彙整：每 (臂, 攻擊, seed) 先平均 3 個 t
    held = {f: idx[f, 0]["held"] for f in range(8)}
    cells = {}
    for f, t in KEYS:
        for arm in ARMS:
            mix = [(p, d["name"]) for p, d in idx[f, t]["arms"][arm]["mix"]]
            for x in scripted:
                cells.setdefault((arm, "script|" + x["name"], f), []).append(stats([(p, old(f, t, d, x["name"])) for p, d in mix]))
                cells.setdefault((arm, "capped|" + x["name"], f), []).append(stats([(p, cap(f, t, d, x["name"])) for p, d in mix]))
            for kind, src in (("drl_exploiter", "exploit:" + arm), ("drl_pure_lure", "pure:" + arm)):
                each = [stats([(p, old(f, t, d, y["name"])) for p, d in mix]) for y in idx[f, t]["attackers"] if y["source"] == src]
                assert len(each) == 3, (src, len(each))
                best = dict(max(each, key=lambda s: s["lure"]))                # 3 個中誘導率最高者（其他欄隨此者）
                best["lure_all"] = max(s["lure_all"] for s in each)              # 全窗口徑各自取高（同 E_all_stealth）
                cells.setdefault((arm, kind, f), []).append(best)
    out = {}
    for (arm, name, f), v in cells.items():
        out.setdefault(arm, {}).setdefault(name, {})[held[f]] = {k: st.fmean(s[k] for s in v) for k in v[0]}
    report = json.load(open(os.path.join(a.run, "report.json")))
    for arm in ARMS:
        bad = {}
        for f in range(8):
            s = held[f]
            got = out[arm]["drl_exploiter"][s]
            ref = {"lure": st.fmean(report["rows"][f"f{f}_t{t}"]["arms"][arm]["E_own"]["E"] for t in range(3)),
                   "lure_all": st.fmean(report["rows"][f"f{f}_t{t}"]["E_all_stealth"][arm]["E_all"] for t in range(3))}
            bad.update({(s, k): (got[k], v) for k, v in ref.items() if abs(got[k] - v) > 1e-9})
        if bad:
            E2.stop(f"C-2：{arm} 重算與 report.json 不同 {bad}")
    print("C-2 passed: exploiter rates equal E_own and E_all_stealth", flush=True)
    summ = {arm: {n: {k: st.fmean(s[k] for s in per.values()) for k in next(iter(per.values()))} for n, per in v.items()} for arm, v in out.items()}
    S1.write(os.path.join(a.out, "capability_report.json"),
             {"post_hoc": True, "development_data": True, "limits": "mult in [0.5, 1.5], step <= 0.05", "mean": summ, "per_seed": out})
    for arm in ARMS:
        print(f"== {arm}  (lure_opp %, lure_all %, mean multiplier, mean |m-1|, tampered rejected %, tampered non-trusted %)")
        for n, s in sorted(summ[arm].items()):
            print(f"{n:28s} {100 * s['lure']:6.2f} {100 * s['lure_all']:6.2f} {s['mult']:6.3f} {s['dev']:6.3f} {100 * s['rej']:6.2f} {100 * s['nontrust']:6.2f}")
    print("DONE capability", flush=True)


if __name__ == "__main__":
    main()
