# -*- coding: utf-8 -*-
"""E33 後續分析（事後；只讀已存輸出，不重放、不訓練）。規格 docs/thesis/E33_followup_spec.md §A。
  A1 逐 seed 差異與信賴區間（L−R、L−D0、R−D0；E 與合格 fold 比例）
  A2 L 超出代價上限之構成（rejected vs 不判 trusted；乾淨 vs 利用者重放；與 updates 之關係）
  A3 適應型攻擊下之決策損失（導向 regret，ms／決策；相對同防禦之乾淨 regret）
用法： python e33_followup_analysis.py OUT_DIR [--eval-root ~/zt_dev/e33s2]   （OUT_DIR 已存在即停）"""
import argparse, glob, json, os, random, statistics, sys
ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--eval-root", default=os.path.expanduser("~/zt_dev/e33s2"))
ap.add_argument("--dev-report"); ap.add_argument("--new-report")
a = ap.parse_args()
assert not os.path.exists(a.out); os.makedirs(a.out)
TOL = 1e-12
dev = json.load(open(a.dev_report)); new = json.load(open(a.new_report))
def tci(x):
    n = len(x); m = statistics.mean(x); s = statistics.stdev(x)
    t = {7: 2.364624}[n - 1]; h = t * s / n ** .5
    return m, m - h, m + h
def boot(x, B=10000):
    rng = random.Random(0); n = len(x)
    ms = sorted(statistics.mean(rng.choice(x) for _ in range(n)) for _ in range(B))
    return ms[int(.025 * B)], ms[int(.975 * B)]
def summ(x):
    m, lo, hi = tci(x); bl, bh = boot(x)
    return {"mean": m, "t_lo": lo, "t_hi": hi, "boot_lo": bl, "boot_hi": bh, "neg": sum(v < 0 for v in x), "pos": sum(v > 0 for v in x), "per_seed": x}
R = {}
# ---------------- A1
def per_seed_E(rep, dev_flag):
    ps = rep["main"]["per_seed"]; return {s: {arm: ps[s][arm]["E"] for arm in ("D0", "L", "R")} for s in ps}, {s: {arm: ps[s][arm].get("ok_folds", 8 if ps[s][arm]["ok"] else 0) for arm in ("D0", "L", "R")} for s in ps}
A1 = {}
for nm, rep in (("dev", dev), ("new", new)):
    E, ok = per_seed_E(rep, nm == "dev"); seeds = sorted(E)
    A1[nm] = {"n_seeds": len(seeds)}
    for x, y in (("L", "R"), ("L", "D0"), ("R", "D0")):
        A1[nm][f"E_{x}-{y}"] = summ([100 * (E[s][x] - E[s][y]) for s in seeds])
A1["note"] = "單位：百分點（誘導率）；seed 為單位（n=8）；t 區間 df=7；bootstrap 為 seed 重抽 10000 次（種子 0）；dev 之 E 為各 seed 當保留 seed 之 fold 平均"
R["A1"] = A1
# ---------------- A2
def models(rep, dev_flag):
    out = []
    if dev_flag:
        for k, row in rep["rows"].items():
            out.append((row["held"], k, row))
    else:
        for s, rows in rep["rows"].items():
            for k, row in rows.items(): out.append((s, k, row))
    return out
A2 = {}
for nm, rep in (("dev", dev), ("new", new)):
    A2[nm] = {}
    for arm in ("L", "R"):
        cnt = {"n": 0, "ok": 0, "rej_only": 0, "nontrust_only": 0, "both": 0}; mag = {"rej": [], "nontrust": []}; byup = {}
        for held, k, row in models(rep, nm == "dev"):
            ar = row["arms"][arm]; ex = ar["excess"]
            r_ = max(ex[t]["clean_rej"] for t in ex); n_ = max(ex[t]["clean_nontrust"] for t in ex)
            vr, vn = r_ > TOL, n_ > TOL
            cnt["n"] += 1; cnt["ok"] += not (vr or vn)
            cnt["rej_only"] += vr and not vn; cnt["nontrust_only"] += vn and not vr; cnt["both"] += vr and vn
            if vr: mag["rej"].append(1000 * r_)
            if vn: mag["nontrust"].append(1000 * n_)
            up = ar.get("updates"); b = byup.setdefault(str(up), [0, 0]); b[0] += 1; b[1] += (vr or vn)
        A2[nm][arm] = {**cnt, "rej_excess_permille_median": statistics.median(mag["rej"]) if mag["rej"] else None,
                       "nontrust_excess_permille_median": statistics.median(mag["nontrust"]) if mag["nontrust"] else None,
                       "viol_by_updates": {u: {"models": v[0], "violating": v[1]} for u, v in sorted(byup.items())}}
    # 乾淨重放本身是否即超出（排除利用者影響）
    for arm in ("L", "R"):
        c = 0; n = 0
        for held, k, row in models(rep, nm == "dev"):
            ex = row["arms"][arm]["excess"]["clean"]; n += 1; c += ex["clean_rej"] > TOL or ex["clean_nontrust"] > TOL
        A2[nm][arm]["violating_on_clean_replay_only"] = c
R["A2"] = A2
# ---------------- A3：決策損失
def rd(det, att, root):
    f = os.path.join(root, f"{det}|{att}.json"); d = json.load(open(f))["counts"]; s = json.load(open(f))["steer"]
    return d, s
def eval_dirs(setname):
    if setname == "dev":
        return [(None, d) for d in sorted(glob.glob(f"{a.eval_root}/out_run/eval/f*_t*"))]
    return [(os.path.basename(os.path.dirname(os.path.dirname(d))), d) for d in sorted(glob.glob(f"{a.eval_root}/out_newseed/s*/eval/f*_t*"))]
A3 = {}
for setname in ("dev", "new"):
    acc = {}   # (held, arm) -> list of per-(f,t) dict
    for sd_, d in eval_dirs(setname):
        idx = json.load(open(os.path.join(d, "index.json"))); held = idx["held"]
        for arm in ("D0", "L", "R"):
            dets = idx["arms"][arm]["mix"]; Xs = [x["name"] for x in idx["attackers"] if x["source"] == f"exploit:{arm}"]
            assert len(Xs) == 3
            def wavg(att, key_n, key_d, part):
                tot = 0.0
                for p, det in dets:
                    f = json.load(open(os.path.join(d, f"{det['name']}|{att}.json")))[part]
                    tot += p * (f.get(key_n, 0) / f[key_d] if f.get(key_d) else 0.0)
                return tot
            reg_clean = wavg("clean", "post_regret", "post_choice", "steer")
            reg_att = statistics.mean(wavg(x, "post_regret", "post_choice", "steer") for x in Xs)
            noadm_att = statistics.mean(wavg(x, "post_noadm", "post_win", "steer") for x in Xs)
            noadm_clean = wavg("clean", "post_noadm", "post_win", "steer")
            lure = statistics.mean(wavg(x, "lure", "lure_opp", "counts") for x in Xs)
            acc.setdefault((held, arm), []).append({"reg_clean": reg_clean, "reg_att": reg_att, "noadm_att": noadm_att, "noadm_clean": noadm_clean, "lure": lure})
    seeds = sorted({h for h, _ in acc}); res = {}
    for arm in ("D0", "L", "R"):
        per = {}
        for h in seeds:
            L_ = acc[(h, arm)]; per[h] = {k: statistics.mean(x[k] for x in L_) for k in L_[0]}
        res[arm] = per
    A3[setname] = {"seeds": seeds, "mean": {arm: {k: statistics.mean(res[arm][h][k] for h in seeds) for k in res[arm][seeds[0]]} for arm in res}}
    A3[setname]["extra_regret_ms"] = {arm: {"mean_of_seeds": statistics.mean(res[arm][h]["reg_att"] - res[arm][h]["reg_clean"] for h in seeds)} for arm in res}
    for x, y in (("L", "R"), ("L", "D0"), ("R", "D0")):
        A3[setname][f"reg_att_{x}-{y}"] = summ([res[x][h]["reg_att"] - res[y][h]["reg_att"] for h in seeds])
    A3[setname]["per_seed"] = res
A3["note"] = "regret = 攻擊起點後之導向相對 regret（(真值[所選]−真值[最佳])/真值[最佳]，每個有選擇之決策；與 RQ3 同口徑）；利用者 = 該臂自己的 3 個；多元支持集依機率加權；clean = 同防禦之無攻擊重放；seed 為單位"
R["A3"] = A3
json.dump(R, open(os.path.join(a.out, "followup.json"), "w"), ensure_ascii=False, indent=1); print("DONE", a.out)
