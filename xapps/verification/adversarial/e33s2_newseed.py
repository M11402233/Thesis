#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""e33s2_newseed.py — E33 第二階段 §6：凍結攻防策略於新 seed 4208–4215 之轉移確認
（docs/thesis/E33_stage2_newseed_spec.md v1）。匯入 e33_stage2／e33s2_logic，不改任何既有檔。

  e33s2_newseed.py check  OUT --run DIR --e31 DIR --e32 DIR   H-1、H-2、H-4、H-7（只讀開發資料；開啟新 seed 即停）
  e33s2_newseed.py eval   OUT --run DIR --e31 DIR --e32 DIR   新 seed 評估 ＋ H-5、H-6（須 check 已通過）
  e33s2_newseed.py report OUT --run DIR                       依規格 §4 彙整與判定
H-3（新 seed 檔案之 sha256）由 e33s2_newseed.sh 執行。"""
import argparse, collections, glob, hashlib, json, multiprocessing as mp, os, random, statistics, sys, time
from types import SimpleNamespace

import psro as P
import e33_stage1 as S1
import e33s2_logic as L
import e33_stage2 as E2

HOME = os.path.expanduser("~")
DATA = os.path.join(HOME, "oran-zt-kpm-verification", "data")
NEW = [str(s) for s in range(4208, 4216)]
DEV = [str(s) for s in range(4200, 4208)]
AUX_FMT = "D50PH_ues50_t300_seed{}_aux"
NEW_AUX, NEW_ANCHOR = os.path.join(DATA, "ues50_ph_r11_heldout_seeds"), os.path.join(DATA, "d50ph_r12a_prefix_heldout")
FOLDS, TSEEDS = E2.FOLDS, E2.TSEEDS
KEYS = ("counts", "steer", "lure", "fixed")


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def patch(override, forbid):
    """override = {seed: (aux 母目錄, 錨點目錄)}：只改這些 seed 之原始檔與錨點來源；forbid = 不得開啟之 seed。"""
    G = P._W["G"]
    if G.SEEDS != DEV:
        E2.stop(f"H-4：估計量集合不是 4200–4207：{G.SEEDS}")
    raw0, init0, dev_anchor = G.raw_seed, G.SeedData.__init__, G.ANCHOR

    def raw_seed(s):
        if s in forbid:
            E2.stop(f"本模式不得開啟 seed {s}")
        if s in override and s not in G._RAW:
            G._RAW[s] = G.H.load_seed(os.path.join(override[s][0], AUX_FMT.format(s)))
        return raw0(s)

    def init(self, seed, exclude):
        if seed in NEW and (set(exclude) != {seed} or [t for t in G.SEEDS if t not in exclude] != DEV):
            E2.stop(f"H-4：seed {seed} 之估計量排除集合 {sorted(exclude)}")
        G.ANCHOR = override[seed][1] if seed in override else dev_anchor
        try:
            init0(self, seed, exclude)
        finally:
            G.ANCHOR = dev_anchor

    G.raw_seed, G.SeedData.__init__ = raw_seed, init


def winit(counter, e31, e32, override, forbid):
    E2.init(counter, e31, e32)
    patch(override, forbid)


def job_list(run):
    """與 e33_stage2.final 相同之工作集合：每 (fold, t) 之全部防禦 × {無攻擊} ∪ 清單中全部攻擊者。"""
    out = []
    for f in FOLDS:
        for t in TSEEDS:
            idx = json.load(open(os.path.join(run, "eval", f"f{f}_t{t}", "index.json")))
            dets = {d["name"]: d for v in idx["arms"].values() for d in [x for _, x in v["mix"]] + [v["last"]] + [dict(E2.FLOOR)]}
            for name, d in dets.items():
                for a in [None] + idx["attackers"]:
                    an = "clean" if a is None else a["name"]
                    out.append({"f": f, "t": t, "name": f"{name}|{an}.json", "det": d, "atk": a,
                                "record": bool(a and a["source"].startswith("exploit:"))})
    return out


def eval_job(j):
    if E2.done(j["path"]):
        return
    s, t0 = j["seed"], time.time()
    res, used = E2.isolated(lambda: E2.counts(E2.load_det(j["det"]), s, None, E2.load_atk(j["atk"]), j["record"], fixed=True),
                            {s}, None, j["path"])
    S1.write(j["path"], dict(res, job=j, opened=used, secs=time.time() - t0))


def run_jobs(a, jobs, override, forbid, label):
    counter, t = mp.Value("i", 0), time.time()
    pool = mp.Pool(a.workers, initializer=winit, initargs=(counter, a.e31, a.e32, override, forbid))
    S1.guarded(pool, eval_job, jobs)
    pool.close(); pool.join()
    print(f"[{label}] {len(jobs)} jobs {time.time() - t:.0f} s", flush=True)


def same(x, y):
    a, b = json.load(open(x)), json.load(open(y))
    return [k for k in KEYS if a.get(k) != b.get(k)]


# ---------------------------------------------------------------- 彙整
def fold_cells(rows, f, ts, tags_basis):
    """同 e33_stage2.report.judge：上限超出量對 t 平均後判 ≤ TOL；E 對 t 平均。rows = {"f{f}_t{t}": row}"""
    cell = {}
    for arm in ("L", "R", "D0"):
        sel = [rows[f"f{f}_t{t}"] for t in ts]
        tags = [g for g in sel[0]["arms"][arm]["excess"] if tags_basis != "clean" or g == "clean"]
        ex = [statistics.fmean(r["arms"][arm]["excess"][g][q] for r in sel) for g in tags for q in ("clean_rej", "clean_nontrust")]
        Es = [r["arms"][arm]["E"] for r in sel]
        cell[arm] = {"ok": all(v <= L.TOL for v in ex), "E": None if None in Es else statistics.fmean(Es)}
    return cell


def seed_cell(rows, ts, basis, need=7):
    """規格 §4(c)：臂於一個新 seed 合格 = 8 個 fold 中守住者 ≥ 7；E = 8 個 fold 之中位數。"""
    folds = [fold_cells(rows, f, ts, basis) for f in FOLDS]
    out = {}
    for arm in ("L", "R", "D0"):
        Es = [c[arm]["E"] for c in folds]
        n = sum(c[arm]["ok"] for c in folds)
        bad = None in Es
        out[arm] = {"ok": n >= need, "ok_folds": n, "E": None if bad else statistics.median(Es),
                    "E_min": None if bad else min(Es), "E_max": None if bad else max(Es)}
    return out, folds


# ---------------------------------------------------------------- 檢查
def check(a):
    run = a.run
    # H-2：凍結物
    man, final = {}, json.load(open(os.path.join(run, "final_manifest.json")))
    for rel, h in final.items():
        if md5(os.path.join(run, rel)) != h:
            E2.stop(f"H-2：與 final_manifest 不符 {rel}")
    for f in FOLDS:
        for t in TSEEDS:
            p = os.path.join(run, "eval", f"f{f}_t{t}", "index.json")
            man[p] = md5(p)
    jobs = job_list(run)
    orig = len([p for p in glob.glob(os.path.join(run, "eval", "f*_t*", "*.json")) if not p.endswith("index.json")])
    if len(jobs) != orig:
        E2.stop(f"H-2：工作數 {len(jobs)} ≠ 開發評估之 {orig}")
    models = {}
    for j in jobs:
        for x in (j["det"], j["atk"]):
            if x and x.get("path"):
                models[x["path"]] = x
    for p, x in models.items():
        z = p if os.path.isfile(p) else p + ".zip"
        man[z] = md5(z)
        rel = os.path.relpath(z, run)
        if rel.startswith("lines" + os.sep) and final.get(rel) != man[z]:
            E2.stop(f"H-2：模型不在凍結清單或不符 {rel}")
    for kind, pre in (("exploit", "X_"), ("exploit_pure", "Y_")):       # 利用者路徑 = 訓練紀錄所記之最佳存檔
        for arm in ("L", "R", "D0"):
            for f in FOLDS:
                for t in TSEEDS:
                    for k in range(3):
                        m = json.load(open(os.path.join(run, kind, f"{arm}_f{f}_t{t}", f"x{k}.json")))["model"]
                        name = f"{pre}{arm}_f{f}t{t}_a{k}"
                        got = {x["path"] for x in models.values() if x.get("name") == name}
                        if got != {m}:
                            E2.stop(f"H-2：{name} 路徑 {got} ≠ {m}")
    here = os.path.dirname(os.path.abspath(__file__))
    for n in ("e33_stage2.py", "e33s2_logic.py", "game_core_hf.py", "e33s2_newseed.py"):
        man[os.path.join(here, n)] = md5(os.path.join(here, n))
    S1.write(os.path.join(a.out, "newseed_manifest.json"), man)
    print(f"H-2 passed: {len(final)} frozen line files, {len(models)} models, {len(jobs)} jobs per seed", flush=True)
    # H-4（靜態）：新 seed 不在估計量集合
    E2.setup(a.e31, a.e32)
    G = P._W["G"]
    if G.SEEDS != DEV or set(G.SEEDS) & set(NEW):
        E2.stop(f"H-4：估計量集合 {G.SEEDS}")
    print("H-4 (static) passed: estimators = 4200-4207; also asserted per new-seed load", flush=True)
    # H-7：本腳本之 fold 層彙整重現開發資料判定之每格
    rep = json.load(open(os.path.join(run, "report.json")))
    basis = rep["config"]["cap_basis"]
    for f in FOLDS:
        c = fold_cells(rep["rows"], f, TSEEDS, basis)
        held = rep["rows"][f"f{f}_t0"]["held"]
        for arm in c:
            w = rep["main"]["per_seed"][held][arm]
            if c[arm]["ok"] != w["ok"] or c[arm]["E"] != w["E"]:
                E2.stop(f"H-7：fold {f} {arm} {c[arm]} ≠ {w}")
    print("H-7 passed: aggregation reproduces development per-seed cells", flush=True)
    # H-1：開發 seed 走「覆寫讀入」分支（來源指向開發目錄），與 out_run/eval 逐位相同
    E2.files_list(a.e31, a.e32)
    files = list(E2.FILES)
    dev_aux, dev_anchor = G.DS.CFG["aux_dir"], G.ANCHOR
    override = {s: (dev_aux, dev_anchor) for s in DEV}
    sel = []
    for j in jobs:
        if j["t"] == j["f"] % 3:
            sel.append(dict(j, seed=files[j["f"]], path=os.path.join(a.out, "h1", f"f{j['f']}_t{j['t']}", j["name"])))
    run_jobs(a, sel, override, set(NEW), "H-1")
    bad = []
    for j in sel:
        d = same(j["path"], os.path.join(run, "eval", f"f{j['f']}_t{j['t']}", j["name"]))
        if d:
            bad.append((j["f"], j["name"], d))
    if bad:
        E2.stop(f"H-1：{len(bad)} 個工作不同，例 {bad[:3]}")
    print(f"H-1 passed: {len(sel)} jobs bit-identical to development evaluation", flush=True)
    print("ALL CHECKS PASSED", flush=True)


# ---------------------------------------------------------------- 新 seed 評估
def evaluate(a):
    man = json.load(open(os.path.join(a.check, "newseed_manifest.json")))
    for p, h in man.items():
        if md5(p) != h:
            E2.stop(f"凍結物變動 {p}")
    base = job_list(a.run)
    override = {s: (NEW_AUX, NEW_ANCHOR) for s in NEW}
    path = lambda root, s, j: os.path.join(root, f"s{s}", "eval", f"f{j['f']}_t{j['t']}", j["name"])
    for s in NEW:
        for f in FOLDS:
            for t in TSEEDS:
                idx = json.load(open(os.path.join(a.run, "eval", f"f{f}_t{t}", "index.json")))
                p = os.path.join(a.out, f"s{s}", "eval", f"f{f}_t{t}", "index.json")
                if not os.path.exists(p):
                    S1.write(p, dict(idx, held=s))
    jobs = [dict(j, seed=s, path=path(a.out, s, j)) for s in NEW for j in base]
    run_jobs(a, jobs, override, set(), "new-seed evaluation")
    for s in NEW:                                          # H-5：D0 × 腳本攻擊不依 (fold, t)
        ref = {}
        for j in base:
            if j["det"]["kind"] != "floor" or (j["atk"] and j["atk"]["kind"] != "scripted"):
                continue
            d = json.load(open(path(a.out, s, j)))
            v = [d.get(k) for k in ("counts", "steer", "fixed")]
            if ref.setdefault(j["name"], v) != v:
                E2.stop(f"H-5：seed {s} {j['name']} 於 f{j['f']}_t{j['t']} 不同")
    print("H-5 passed", flush=True)
    pick = random.Random(3300).sample(jobs, 20)
    rerun = [dict(j, path=os.path.join(a.out, "h6", f"{i}.json")) for i, j in enumerate(pick)]
    run_jobs(a, rerun, override, set(), "H-6")
    for j, r in zip(pick, rerun):
        d = same(j["path"], r["path"])
        if d:
            E2.stop(f"H-6：{j['path']} {d}")
    print("H-6 passed", flush=True)
    print("DONE eval", flush=True)


# ---------------------------------------------------------------- 彙整
def report(a):
    dev = json.load(open(os.path.join(a.run, "report.json")))
    cfg = dev["config"]
    basis = cfg["cap_basis"]
    rows = {}
    for s in NEW:
        d = os.path.join(a.out, f"s{s}")
        if not os.path.exists(os.path.join(d, "report.json")):
            if not os.path.exists(os.path.join(d, "lines")):
                os.symlink(os.path.join(os.path.abspath(a.run), "lines"), os.path.join(d, "lines"))
            S1.write(os.path.join(d, "config.json"), cfg)
            E2.report(SimpleNamespace(out=d))              # 逐列算法同開發資料；其 main／判定段（以 fold 為單位）於此無意義
            x = json.load(open(os.path.join(d, "report.json")))
            S1.write(os.path.join(d, "report.json"), {"seed": s, "rows": x["rows"]})
        rows[s] = json.load(open(os.path.join(d, "report.json")))["rows"]

    def judge(ts):
        per, folds = {}, {}
        for s in NEW:
            per[s], folds[s] = seed_cell(rows[s], ts, basis)
        return dict(L.verdict(per, cfg["margin"]), per_seed=per), folds

    main_, folds = judge(TSEEDS)
    each_t = {t: judge([t])[0] for t in TSEEDS}
    model_ok = {s: {f"{arm}_f{f}_t{t}": all(v <= L.TOL for g, q in rows[s][f"f{f}_t{t}"]["arms"][arm]["excess"].items()
                                            if basis != "clean" or g == "clean" for v in q.values())
                    for arm in ("L", "R") for f in FOLDS for t in TSEEDS} for s in NEW}
    out = {"new_seeds": NEW, "config": cfg, "main": main_, "by_train_seed": each_t, "per_fold": folds, "per_model_ok": model_ok,
           "development_verdict": {k: dev["main"][k] for k in ("verdict", "L_better_seeds", "R_not_worse_seeds")},
           "rows": rows}
    S1.write(os.path.join(a.out, "newseed_report.json"), out)
    v = main_
    print("NEW-SEED", v["verdict"], "| L better", v["L_better_seeds"], "R not worse", v["R_not_worse_seeds"], "| no arm below D0", v["no_arm_below_D0"])
    print("by training seed", {t: x["verdict"] for t, x in each_t.items()})
    for s, c in v["per_seed"].items():
        print(" ", s, {arm: (x["ok_folds"], None if x["E"] is None else round(x["E"], 4)) for arm, x in c.items()})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "eval", "report"]); ap.add_argument("out")
    ap.add_argument("--run", required=True); ap.add_argument("--e31"); ap.add_argument("--e32"); ap.add_argument("--check")
    ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args()
    a.out, a.run = os.path.abspath(a.out), os.path.abspath(a.run)
    P.DET_KEYS = ("det_R_all", "det_n_all")
    if a.cmd == "check":
        if os.path.exists(a.out):
            sys.exit("輸出目錄已存在則停")
        os.makedirs(a.out)
        check(a)
    elif a.cmd == "eval":
        os.makedirs(a.out, exist_ok=True)
        evaluate(a)
    else:
        if os.path.exists(os.path.join(a.out, "newseed_report.json")):
            sys.exit("拒絕覆寫 newseed_report.json")
        report(a)


if __name__ == "__main__":
    main()
