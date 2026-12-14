#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""e34_decision.py — E34 決策保護同口徑比較（docs/thesis/E34_decision_protection_spec.md v1）。不訓練、不改既有檔。
usage（環境同 E32）: e34_decision.py check|run [--out DIR] --e31 DIR --e32 DIR --v3 RQ3_d50ph.json [--workers n]
run 先跑全部檢查，通過才寫結果（2026-12-03 使用者同意執行）。
P-loc／P-true 不套用偵測端之發布時間與硬性限制（揭露）；共同窗 = none、P-loc、P-true 與各偵測端 C_strict 皆有決策。"""
import argparse, collections, hashlib, json, multiprocessing as mp, os, random, sys

import numpy as np
import psro as P
import defender_pair as D
import rule_baseline as B
import game_core_hf                                         # 設定 sys.path
import run_RQ3_decision_replay as R
import run_RQ3_d50ph as Q

DEV = {str(s) for s in range(4200, 4208)}
DRAWS = 200
STEPS = (0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.2, 0.05)
SCEN = [("clean", None)] + [(f"step_x{m}", ("step", m)) for m in STEPS] + [("drift_1pct", ("drift", 0.01)), ("drift_2pct", ("drift", 0.02))]
RQ3 = {"step_x0.8": ("step", 0.8), "step_x0.6": ("step", 0.6), "drift_1pct": ("drift", 0.01), "drift_2pct": ("drift", 0.02)}


def stop(m):
    raise RuntimeError("✗ " + m)


def windows(sd, cell, det, spec):
    """逐窗記錄：判定、發布時間、上報值、真值、上報節點；另回傳 episode 計數（供 K-2）"""
    G, E = P._W["G"], P._W["E"]
    atk = None if spec is None else G.ScriptedAttack(*spec)
    ep = E.new_episode(sd, cell) if cell is not None else G.Episode(sd, None)
    ep.det_mode, ep.obs_plus = getattr(det, "det_mode", "F"), getattr(det, "obs_plus", False)
    rows = []
    while ep.k < sd.n:
        k = ep.k
        ep.begin(multiplier=None if atk is None else atk.multiplier(ep))
        G.B.decide_pending(ep, det)
        rep, tam, hard_loc = dict(ep.reported), ep.tampered, set(ep.view.located[k])
        present = {c for c, u in ep.cells.items() if c != G.LTE and u}
        pub = ep.view.pub[k]
        decs = ep.end()
        rows.append((k, decs, pub, rep, dict(sd.truth[k]), present, tam, hard_loc))
    return rows, dict(ep.stats)


def strict(row):
    k, decs, pub, _, _, present, _, _ = row
    return {j for j, d in decs.items() if d == "trusted" and j in present and pub <= k}


def hard(row):
    """不可由隨機排除改變者：未發布、hold、absent、abstain、定位、非評估集合"""
    k, decs, pub, _, _, present, _, loc = row
    return {j for j in present if pub > k or j in loc or decs.get(j) in (None, "hold", "absent", "abstain")}


def restrict(row):
    k, decs, pub, _, _, present, _, _ = row
    return {j for j, d in decs.items() if d in ("trusted", "low-trust") and j in present and pub <= k}


def choose(row, kind, cell=None, rng=None):
    rep, truth, present = row[3], row[4], row[5]
    if kind == "none":
        return R.decide(rep, present)
    if kind == "restrict":
        return R.decide(rep, restrict(row))
    if kind == "strict":
        return R.decide(rep, strict(row))
    if kind == "loc":
        return R.decide(rep, present - ({cell} if row[6] else set()))
    if kind == "true":
        return R.decide(truth, present)
    fixed = hard(row); soft = sorted(present - fixed)                  # rand：與 strict 同數量
    n = len(present - strict(row)) - len(fixed)
    if n < 0:
        stop("K-4 硬限制數 > 排除數")
    return R.decide(rep, set(soft) - set(rng.sample(soft, n)))


def score(rows, sd, cell, pick):
    a = collections.Counter()
    for row in rows:
        k, truth = row[0], row[4]
        if k < sd.t0 or len(truth) < 2:
            continue
        opt = min(truth, key=lambda c: truth[c]); ch = pick(row)
        a["win"] += 1
        if ch is None:
            continue
        a["avail"] += 1; a["wrong"] += ch != opt
        g = truth.get(ch, np.nan) - truth[opt]
        if not np.isnan(g):
            a["rs"] += g; a["rn"] += 1
        a["lured_all"] += cell is not None and ch == cell and cell != opt
        if cell is not None and cell in truth and cell != opt:
            a["opp"] += 1; a["lured"] += ch == cell
    return a


def ratios(a):
    r = lambda x, y: a[x] / a[y] if a[y] else None
    return {"availability": r("avail", "win"), "lured": r("lured", "opp"), "wrong": r("wrong", "avail"), "regret_ms": r("rs", "rn")}


def close(x, y, what):
    if (x is None) != (y is None) or (x is not None and abs(x - y) > 1e-12):
        stop(f"{what}: {x} != {y}")


def detectors(fold, e31, e32):
    """[(名稱, 偵測端, 是否回退 D0)]；第 0 個為 D0"""
    E = P._W["E"]
    out = [("D0", E.FloorDetector(), False)]
    sel = [s for s in json.load(open(os.path.join(e32, "selection.json"))) if s["fold"] == fold and s["version"] == "main"][0]
    for f, q in sel["families"].items():
        out.append((f"main|{f}", B.RuleDetector(f, q["L"], B.INF if q["theta"] is None else q["theta"], q["target"]) if q else E.FloorDetector(), not q))
    for s in json.load(open(os.path.join(e31, "selection.json"))):
        if s["arm"] == "C-TLp" and s["fold"] == fold:
            if s["selected"]:
                path = os.path.join(e31, "models", f"C-TLp_t{s['t']}_f{fold}", f"step{s['selected']}")
                out.append((f"C-TLp|{s['t']}|{s['selected']}", D.learned(path, s["obs"]), False))
            else:
                out.append((f"C-TLp|{s['t']}|fallback", E.FloorDetector(), True))
    return out


def short(key):
    return "TL+_t" + key.split("|")[1] if key.startswith("C-TLp") else key.split("|")[-1]


def tally(a, row, cell, ch):
    """一個固定評估窗之累加；ch 可為 None（無決策 = 未誘導）"""
    truth = row[4]
    opt = min(truth, key=lambda c: truth[c])
    a["win"] += 1
    if ch is None:
        return
    a["avail"] += 1; a["wrong"] += ch != opt
    g = truth.get(ch, np.nan) - truth[opt]
    if not np.isnan(g):
        a["rs"] += g; a["rn"] += 1
        if truth[opt] > 0:
            a["rel"] += g / truth[opt]; a["reln"] += 1
    a["lured_all"] += cell is not None and ch == cell and cell != opt
    if cell is not None and cell in truth and cell != opt:
        a["opp"] += 1; a["lured"] += ch == cell


def out_metrics(a):
    r = lambda x, y: a[x] / a[y] if a[y] else None
    return {"windows": a["win"], "lure_all": r("lured_all", "win"), "lure_cond": r("lured", "opp"), "opportunities": a["opp"],
            "availability": r("avail", "win"), "wrong": r("wrong", "avail"), "regret_ms": r("rs", "rn"), "regret_rel": r("rel", "reln")}


def run_task(job):
    fold, e31, e32 = job
    ds = P._W["ds"]; held = ds.files[fold]
    if held not in DEV:
        stop("K-5 非開發 seed")
    sd = ds.get(held, None)
    U = Q.cross_check_prb(held)["U"]
    dets = detectors(fold, e31, e32)
    res = {"seed": held, "fallback": {short(k): fb for k, _, fb in dets}, "scen": {}, "clean_cost": {}}
    for name, spec in SCEN:
        own, com = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
        ncom = nall = 0
        for cell in (sd.cells_all if spec else [None]):
            allrows, stats = {}, {}
            for key, det, _ in dets:
                allrows[short(key)], stats[short(key)] = windows(sd, cell, det, spec)
            base = allrows["D0"]
            for i, row0 in enumerate(base):
                k, truth = row0[0], row0[4]
                if k < sd.t0 or len(truth) < 2:
                    continue
                ch = {"none": choose(row0, "none"), "P-loc": choose(row0, "loc", cell), "P-true": choose(row0, "true")}
                for d, rows in allrows.items():
                    if rows[i][3] != row0[3]:
                        stop(f"上報值因偵測端而異 {held} {name} {k} {d}")
                    ch[d] = choose(rows[i], "strict")
                    ch[d + "|restrict"] = choose(rows[i], "restrict")
                common = all(v is not None for n, v in ch.items() if not n.endswith("|restrict"))
                nall += 1; ncom += common
                for n, v in ch.items():
                    tally(own[n], row0, cell, v)
                    if common and not n.endswith("|restrict"):
                        tally(com[n], row0, cell, v)
            for d, rows in allrows.items():                       # 隨機排除：每偵測端各自對齊，200 次
                rng = random.Random(int(hashlib.sha256(f"{held}|{cell}|{name}|{d}".encode()).hexdigest(), 16))
                ev = [r for r in rows if r[0] >= sd.t0 and len(r[4]) >= 2]
                for _ in range(DRAWS):
                    for r in ev:
                        tally(own["rand:" + d], r, cell, choose(r, "rand", cell, rng))
            if spec is None:                                      # 乾淨代價
                for d, rows in allrows.items():
                    st = stats[d]
                    ev = [r for r in rows if r[0] >= sd.t0]
                    num = sum(U.get((j, r[0]), 0) for r in ev for j in strict(r)); den = sum(U.get((j, r[0]), 0) for r in ev for j in r[5])
                    two = [r for r in ev if len(r[4]) >= 2]
                    res["clean_cost"][d] = {"clean_nontrust": st.get("clean_nontrust", 0) / st["clean_n"], "clean_rej": st.get("clean_rej", 0) / st["clean_n"],
                        "opt_excluded": sum(min(r[4], key=lambda c: r[4][c]) not in strict(r) for r in two) / len(two),
                        "sched_share_admitted": num / den if den else None,
                        "late_windows": sum(r[2] > r[0] for r in ev), "mean_wait_s": sum(r[2] - r[0] for r in ev) / len(ev)}
        res["scen"][name] = {"own": {n: out_metrics(a) for n, a in own.items()}, "common": {n: out_metrics(a) for n, a in com.items()},
                             "windows": nall, "common_windows": ncom}
    d0 = res["clean_cost"]["D0"]
    for c in res["clean_cost"].values():
        c["within_caps"] = c["clean_nontrust"] <= d0["clean_nontrust"] and c["clean_rej"] <= d0["clean_rej"]
    return res


def task(job):
    fold, e31, e32, v3 = job
    ds = P._W["ds"]; held = ds.files[fold]; opened, get = set(), ds.get
    def logged(s, test=None):
        opened.add(str(s)); return get(s, test)
    ds.get = logged
    try:
        sd = ds.get(held, None); E = P._W["E"]; ref = json.load(open(v3))["by_seed"][held]
        # K-1：D0 = RQ3 v3（當秒 C_none、C_strict）
        for name, spec in [("clean", None)] + list(RQ3.items()):
            tot = {p: collections.Counter() for p in ("none", "strict", "restrict")}
            for cell in (sd.cells_all if spec else [None]):
                rows, _ = windows(sd, cell, E.FloorDetector(), spec)
                for p in tot:
                    tot[p].update(score(rows, sd, cell, lambda r, p=p: choose(r, p)))
                if cell in (None, sd.cells_all[0]):                     # K-4、K-6、P-true
                    fp = hashlib.sha256(f"{held}|{cell}|{name}".encode()).hexdigest()
                    runs = []
                    for _ in range(2):
                        rng = random.Random(int(fp, 16)); runs.append([choose(r, "rand", cell, rng) for _ in range(3) for r in rows if r[0] >= sd.t0])
                    if runs[0] != runs[1]:
                        stop("K-6 隨機排除不重現")
                    for r in rows:                                      # K-3：乾淨時 P-true 之選擇 = C_none
                        if spec is None and choose(r, "true") != choose(r, "none"):
                            stop(f"K-3 seed {held} 窗 {r[0]}")
                        if len(hard(r)) > len(r[5] - strict(r)) or not strict(r) <= r[5] - hard(r):
                            stop(f"K-4 seed {held} 窗 {r[0]}")
            cand = [k for k in ref if k.startswith("v21|") and k.split("|")[1] == name]
            if len(cand) != 1:
                cand = [k for k in ref if k.startswith("v21|") and name == "clean" and ref[k]["same_second|C_none"]["lured"] is None]
            if len(cand) != 1:
                stop(f"K-1 找不到 v3 鍵 {name}: {list(ref)[:6]}")
            for p, col in (("none", "same_second|C_none"), ("strict", "same_second|C_strict"), ("restrict", "same_second|C_restrict_annot")):
                m = ratios(tot[p])
                for f in m:
                    close(m[f], ref[cand[0]][col][f], f"K-1 seed {held} {name} {col} {f}")
        # K-2：各偵測端之計數 = E31／E32
        want = {(r["fold"], r["key"]): r for r in json.load(open(os.path.join(e32, "eval.json")))["eval"]}
        dets = [(key, det) for key, det, fb in detectors(fold, e31, e32)[1:] if not fb]
        for key, det in dets:
            for sc, spec in (("drift", ("drift", 0.01)), ("clean", None)):
                c = collections.Counter()
                for cell in (sd.cells_all if spec else [None]):
                    for k, v in windows(sd, cell, det, spec)[1].items():
                        c[k] += v
                exp = want[(fold, key)]["scen"][sc]["counts"]
                for k in set(exp) | set(c):
                    if abs(c.get(k, 0) - exp.get(k, 0)) > 1e-9:
                        stop(f"K-2 {key} {sc} {k}: {c.get(k, 0)} != {exp.get(k, 0)}")
    finally:
        ds.get = get
    if not opened <= DEV:
        stop(f"K-5 開啟 {opened}")
    return held, len(dets)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "run"]); ap.add_argument("--out")
    for o in ("--e31", "--e32", "--v3"):
        ap.add_argument(o, required=True)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    if os.environ.get("ZT_HF_FUSION") != "v21-dA0":
        sys.exit("須 ZT_HF_FUSION=v21-dA0")
    if a.cmd == "run" and (not a.out or os.path.exists(a.out)):
        sys.exit("run 須給不存在之 --out")
    with mp.Pool(a.workers, initializer=P._init_worker) as pool:
        for s, n in pool.imap(task, [(f, a.e31, a.e32, a.v3) for f in range(8)]):
            print(f"seed {s}: K-1–K-6 passed ({n} detectors)", flush=True)
        print("ALL CHECKS PASSED", flush=True)
        if a.cmd == "run":
            res = []
            for x in pool.imap(run_task, [(f, a.e31, a.e32) for f in range(8)]):
                res.append(x); print("done seed", x["seed"], flush=True)
            os.makedirs(a.out)
            json.dump({"spec": "E34_decision_protection_spec.md v1", "post_hoc_design": True, "development_seeds": sorted(DEV), "draws": DRAWS,
                       "script_md5": hashlib.md5(open(__file__, "rb").read()).hexdigest(), "by_seed": res}, open(os.path.join(a.out, "E34.json"), "w"), indent=1)
            print("DONE", flush=True)


if __name__ == "__main__":
    main()
