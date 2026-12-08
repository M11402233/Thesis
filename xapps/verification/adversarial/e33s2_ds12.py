#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""e33s2_ds12.py — E33 第二階段凍結策略於 D-S12（12 UE）之轉移（docs/thesis/DS12_transfer_spec.md §12）。
匯入 e33_stage2／e33s2_newseed，不改任何既有檔。D-S12 seed 42xx 以代號 142xx 讀入（錨點以代號建連結）。
usage: e33s2_ds12.py OUT --run DIR --e31 DIR --e32 DIR [--workers N]     輸出目錄已存在則停"""
import argparse, json, multiprocessing as mp, os, sys, time
from types import SimpleNamespace

import psro as P
import e33_stage1 as S1
import e33s2_logic as L
import e33_stage2 as E2
import e33s2_newseed as NS

DEV, FOLDS, TSEEDS = NS.DEV, NS.FOLDS, NS.TSEEDS
ALIAS = {s: "1" + s for s in DEV}                          # 42xx → 142xx
S12_AUX, S12_ANCHOR = os.path.join(NS.DATA, "ues12_ph_r11_seeds"), os.path.join(NS.DATA, "ds12_r12a_prefix")
S12_FMT = "DS12_ues12_t300_seed{}_aux"
MODES = ("zero", "recal")


def patch(aux_of, anchor_dir, seeds):
    """aux_of = {代號: (aux 完整路徑)}；seeds 非 None 時改估計量集合（重新校準）。C_i 之基數版（依 N_known）不得被呼叫。"""
    G = P._W["G"]
    raw0, init0, dev_anchor = G.raw_seed, G.SeedData.__init__, G.ANCHOR

    def raw_seed(s):
        if s in aux_of and s not in G._RAW:
            G._RAW[s] = G.H.load_seed(aux_of[s])
        return raw0(s)

    def init(self, seed, exclude):
        G.ANCHOR = anchor_dir if seed in aux_of else dev_anchor
        try:
            init0(self, seed, exclude)
        finally:
            G.ANCHOR = dev_anchor

    def no_count_ci(*a, **k):
        E2.stop("T-3：路徑上呼叫了依 N_known 之基數版 C_i")

    G.raw_seed, G.SeedData.__init__ = raw_seed, init
    import attack_generators as AG                           # 不規則攻擊之亂數鍵含資料 seed：代號換回原編號
    rng0 = AG.rng_for
    AG.rng_for = lambda data_seed, *a: rng0(int(data_seed) - (10000 if int(data_seed) >= 10000 else 0), *a)
    G.X.verify_ci = no_count_ci
    if seeds is not None:
        G.SEEDS = list(seeds)


def winit(counter, e31, e32, aux_of, anchor_dir, seeds):
    E2.init(counter, e31, e32)
    patch(aux_of, anchor_dir, seeds)


def eval_job(j):
    if E2.done(j["path"]):
        return
    s, test = j["seed"], j["test"]
    res, used = E2.isolated(lambda: E2.counts(E2.load_det(j["det"]), s, test, E2.load_atk(j["atk"]), j["record"], fixed=True),
                            {s}, test, j["path"])
    S1.write(j["path"], dict(res, job=j, opened=used))


def run(a, jobs, aux_of, anchor_dir, seeds, label):
    t = time.time()
    pool = mp.Pool(a.workers, initializer=winit, initargs=(mp.Value("i", 0), a.e31, a.e32, aux_of, anchor_dir, seeds))
    S1.guarded(pool, eval_job, jobs)
    pool.close(); pool.join()
    print(f"[{label}] {len(jobs)} jobs {time.time() - t:.0f} s", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--run", required=True); ap.add_argument("--e31"); ap.add_argument("--e32")
    ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args()
    a.out, a.run = os.path.abspath(a.out), os.path.abspath(a.run)
    P.DET_KEYS = ("det_R_all", "det_n_all")
    if os.path.exists(a.out):
        sys.exit("輸出目錄已存在則停")
    os.makedirs(a.out)
    E2.files_list(a.e31, a.e32)
    held = list(E2.FILES)
    G = P._W["G"]
    base = NS.job_list(a.run)
    anchor = os.path.join(a.out, "anchor")
    os.makedirs(anchor)
    for s in DEV:
        os.symlink(os.path.join(S12_ANCHOR, f"seed{s}_on"), os.path.join(anchor, f"seed{ALIAS[s]}_on"))
    # T-1：同一代號機制指向開發資料 → 與 out_run/eval 逐位相同
    t1_anchor = os.path.join(a.out, "anchor_t1")
    os.makedirs(t1_anchor)
    for s in DEV:
        os.symlink(os.path.join(G.ANCHOR, f"seed{s}_on"), os.path.join(t1_anchor, f"seed{ALIAS[s]}_on"))
    dev_aux = {ALIAS[s]: os.path.join(G.DS.CFG["aux_dir"], NS.AUX_FMT.format(s)) for s in DEV}
    sel = [dict(j, seed=ALIAS[held[j["f"]]], test=held[j["f"]], path=os.path.join(a.out, "t1", f"f{j['f']}_t{j['t']}", j["name"]))
           for j in base if j["t"] == j["f"] % 3]
    run(a, sel, dev_aux, t1_anchor, None, "T-1")
    for j in sel:
        d = NS.same(j["path"], os.path.join(a.run, "eval", f"f{j['f']}_t{j['t']}", j["name"]))
        if d:
            E2.stop(f"T-1：{j['path']} {d}")
    print(f"T-1 passed: {len(sel)} jobs bit-identical via the alias path", flush=True)
    s12_aux = {ALIAS[s]: os.path.join(S12_AUX, S12_FMT.format(s)) for s in DEV}
    for mode in MODES:
        seeds = None if mode == "zero" else [ALIAS[s] for s in DEV]
        root = os.path.join(a.out, mode)
        jobs = []
        for j in base:
            h = held[j["f"]]
            jobs.append(dict(j, seed=ALIAS[h], test=h if mode == "zero" else None,
                             path=os.path.join(root, "eval", f"f{j['f']}_t{j['t']}", j["name"])))
        for f in FOLDS:
            for t in TSEEDS:
                idx = json.load(open(os.path.join(a.run, "eval", f"f{f}_t{t}", "index.json")))
                S1.write(os.path.join(root, "eval", f"f{f}_t{t}", "index.json"), dict(idx, held=held[f]))
        run(a, jobs, s12_aux, anchor, seeds, f"D-S12 {mode}")
        os.symlink(os.path.join(a.run, "lines"), os.path.join(root, "lines"))
        S1.write(os.path.join(root, "config.json"), json.load(open(os.path.join(a.run, "config.json"))))
        E2.report(SimpleNamespace(out=root))                 # 逐列與逐 seed 算法同開發資料；其 verdict 欄於 D-S12 不採用（只描述）
        ps = json.load(open(os.path.join(root, "report.json")))["main"]["per_seed"]
        for arm in ("L", "R", "D0"):
            E = [c[arm]["E"] for c in ps.values()]
            print(f"S12 {mode} {arm}: mean E {100 * sum(E) / len(E):.2f} ok {sum(c[arm]['ok'] for c in ps.values())}/8", flush=True)
    print("DONE ds12", flush=True)


if __name__ == "__main__":
    main()
