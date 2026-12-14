#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""final_eval_e30v2.py — E30 v2 之最終確認（E30_v2_spec.md §V2-5；細節見 E30_v2_final_eval_spec.md）。
每組最後之 σ_D 與規則版 D0，於新 seed 4216–4223 × 8 個 fold 模型評估；不訓練、不重選。匯入 psro／j5_eval，不改任何既有檔。

  check  OUT --root R              只讀開發資料（開啟新 seed 即停）；可在佇列未跑完時執行
  freeze OUT --root R              18 組齊全後，記下程式、規格、state.json 與模型之 md5；不讀新 seed
  eval   OUT --root R --aux A --anchor B    須 freeze 已完成且 md5 全部相符
  report OUT                       彙整與判定（只讀 OUT）
  --selftest                       report 之判定邏輯單元測試（不讀資料）
R = 含 psro_v21-dA0_e30_*_v15_v2/ 之目錄。環境變數須與 e30v2_chain.sh 相同。"""
import argparse, collections, glob, hashlib, json, multiprocessing as mp, os, random, statistics, sys, time

DEV = [str(s) for s in range(4200, 4208)]
NEW = [str(s) for s in range(4216, 4224)]
FOLDS = list(range(8))
AUX_FMT = "D50PH_ues50_t300_seed{}_aux"
MODES = {"TL": "psro_v21-dA0_e30_TL_plus_v15_v2", "T": "psro_v21-dA0_e30_T_plus_v15_v2", "F": "psro_v21-dA0_e30_v15_v2"}
LEVELS = ("O-full", "O-outcome")
TSEEDS = (0, 1, 2)
ENV = {"ZT_DATASET": "d50ph", "ZT_DELAY_SOURCE": "percell_uemed", "ZT_FUSION_ORDER": "severity", "ZT_HF_FUSION": "v21-dA0"}
SPECS = ("E30_v2_spec.md", "E30_v2_final_eval_spec.md")
T975_DF7 = 2.3646242510102993
TIE = 1e-12                       # 混合策略加權之浮點誤差容許；不是容許差
NEED = 6                          # §V2-5：8 個新 seed 中 ≥ 6 個
HERE = os.path.dirname(os.path.abspath(__file__))


def stop(msg):
    raise SystemExit("✗ " + msg + "；停止，請回報，勿調參數。")


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, default=float)
    os.replace(path + ".tmp", path)


# ---------------------------------------------------------------- 組別與工作清單
def support(sig, pool):
    """最後之混合策略：[(權重, 池成員)]；被中斷之組池可能比 σ 多一個成員，只取 σ 所涵蓋者"""
    if len(sig) > len(pool):
        stop(f"σ 長度 {len(sig)} > 池 {len(pool)}")
    return [(w, pool[i]) for i, w in enumerate(sig) if w > TIE]


def load_groups(root, require_all):
    out = {}
    for m, d in MODES.items():
        for lv in LEVELS:
            for t in TSEEDS:
                p = os.path.join(root, d, lv, f"t{t}", "state.json")
                st = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None
                if st is None or not st.get("history"):      # 只有 Round 0（G4）不算一組結果
                    if require_all:
                        stop(f"缺組 {m} {lv} t{t}（{p}）")
                    continue
                if not st.get("v2") or st.get("det_mode") != m or st.get("payoff_split") != "train":
                    stop(f"{p} 之 v2／det_mode／payoff_split 不符")
                out[f"{m}_{lv}_t{t}"] = {"mode": m, "level": lv, "t": t, "path": p, "st": st}
    return out


def paths_ok(strat):
    for p in strat.get("paths", {}).values():
        if not (os.path.exists(p + ".zip") or os.path.exists(p + ".floor.json")):
            stop(f"缺模型 {p}")


def det_key(strat, fold):
    """偵測端之實體身分（跨組去重）。同名之 D3 在不同組是不同模型。"""
    if strat["kind"] == "floor":
        return "D0"
    p = strat["paths"][str(fold)]
    return "D0" if os.path.exists(p + ".floor.json") else p


def atk_key(strat, fold):
    if strat is None:
        return "clean"
    return strat["paths"][str(fold)] if "paths" in strat else strat["name"]


def group_strategies(g, P):
    st = g["st"]
    dets = support(st["sigma"]["D"], st["D"])
    atks = support(st["sigma"]["A"], st["A"])
    floor = {"name": "D0", "kind": "floor"}
    return {"floor": floor, "dets": dets, "atks": atks, "scripts": P.initial_attackers(), "lists": P.list_panel()}


def group_pairs(s):
    ds = {d["name"]: d for _, d in s["dets"]} | {"D0": s["floor"]}
    ats = [None] + s["scripts"] + [a for _, a in s["atks"]] + s["lists"]
    return [(d, a) for d in ds.values() for a in {("clean" if a is None else a["name"]): a for a in ats}.values()]


# ---------------------------------------------------------------- 工作行程
def winit(override, forbid):
    """override = {seed: (aux 母目錄, 錨點目錄)}：只改這些 seed 之原始檔與錨點來源；forbid = 不得開啟之 seed。"""
    global P
    import psro as P
    P._init_worker()
    G = P._W["G"]
    if G.SEEDS != DEV or G.ATK_PEER_OBS:
        stop("估計量集合不是 4200–4207，或攻擊者觀測含 peer 中位數")
    raw0, init0, dev_anchor = G.raw_seed, G.SeedData.__init__, G.ANCHOR

    def raw_seed(s):
        if s in forbid:
            stop(f"本模式不得開啟 seed {s}")
        if s in override and s not in G._RAW:
            G._RAW[s] = G.H.load_seed(os.path.join(override[s][0], AUX_FMT.format(s)))
        return raw0(s)

    def init(self, seed, exclude):
        if seed in NEW and len([t for t in G.SEEDS if t not in exclude]) != 6:
            stop(f"seed {seed} 之估計量不是 6 個訓練 seed：{sorted(exclude)}")
        G.ANCHOR = override[seed][1] if seed in override else dev_anchor
        try:
            init0(self, seed, exclude)
        finally:
            G.ANCHOR = dev_anchor

    G.raw_seed, G.SeedData.__init__ = raw_seed, init


def seed_data(seed, fold, split):
    """split="fold6"：估計量 = 該 fold 之 6 個訓練 seed（新 seed 用）；"test"：psro payoff_test 之口徑（開發檢查用）"""
    G, ds = P._W["G"], P._W["ds"]
    if split == "test":
        return ds.get(seed)
    train, val, held = P.split_v2(fold, ds.files)
    excl = frozenset({seed, val, held})
    if [t for t in G.SEEDS if t not in excl] != train:
        stop(f"估計量集合不是 fold {fold} 之訓練 seed：{sorted(excl)}")
    if (seed, excl) not in ds._c:
        ds._c[(seed, excl)] = G.SeedData(seed, excl)
    return ds._c[(seed, excl)]


def game_counts(sd, dstrat, astrat, fold):
    """同 psro._eval_job 之累計；不用 T0Cache（其鍵含 det.name，跨組同名會取到別組狀態）。"""
    G, E = P._W["G"], P._W["E"]
    det = P._load(dstrat, fold, "det")
    atk = None if astrat is None else P._load(astrat, fold, "atk")
    tot = collections.Counter()
    if atk is None:                                          # 無攻擊重放：同 psro._clean_job
        eps = [G.run_episode(G.Episode(sd, None), det)]
    else:
        eps = [G.run_episode(E.new_episode(sd, cell), det, atk) for cell in sd.cells_all]
    for ep in eps:
        for k, v in ep.stats.items():
            tot[k] += v
    return dict(tot)


def e29_counts(sd, seed, dstrat, fold):
    """E29 攻擊集：原樣呼叫 j5_eval.task，只換掉它的資料物件。"""
    import types
    import j5_eval as J
    J._C["ds"] = types.SimpleNamespace(files=[seed] * 8, get=lambda s: sd)
    return J.task((dstrat, fold))[3]


def job(j):
    if os.path.exists(j["out"]):
        return
    sd = seed_data(j["seed"], j["fold"], j["split"])
    t = time.time()
    if j["kind"] == "game":
        res = game_counts(sd, j["det"], j["atk"], j["fold"])
    else:
        res = e29_counts(sd, j["seed"], j["det"], j["fold"])
    write(j["out"], {"job": j, "res": res, "secs": time.time() - t})


def make_job(outdir, kind, seed, fold, split, det, atk):
    key = [kind, seed, fold, split, det_key(det, fold), atk_key(atk, fold) if kind == "game" else "e29"]
    # det.name 只用於紀錄；模型由 paths 決定
    return {"kind": kind, "seed": seed, "fold": fold, "split": split, "det": det, "atk": atk, "key": key,
            "out": os.path.join(outdir, hashlib.sha256(json.dumps(key).encode()).hexdigest()[:24] + ".json")}


def run_jobs(jobs, workers, override, forbid, label):
    jobs = list({j["out"]: j for j in jobs}.values())
    t = time.time()
    with mp.Pool(workers, initializer=winit, initargs=(override, forbid)) as pool:
        for n, _ in enumerate(pool.imap_unordered(job, jobs, chunksize=1), 1):
            if n % 100 == 0 or n == len(jobs):
                print(f"[{label}] {n}/{len(jobs)} {time.time() - t:.0f} s", flush=True)
    return jobs


def result(j):
    return json.load(open(j["out"], encoding="utf-8"))["res"]


def diff_counts(got, want):
    keys = set(got) | set(want)
    return {k: (got.get(k, 0), want.get(k, 0)) for k in keys
            if abs(got.get(k, 0) - want.get(k, 0)) > 1e-9 * max(1.0, abs(want.get(k, 0)))}


# ---------------------------------------------------------------- check（只讀開發資料）
def check(a):
    import psro as PS
    groups = load_groups(a.root, require_all=False)
    if a.groups:
        groups = {k: v for k, v in groups.items() if k in a.groups.split(",")}
    if not groups:
        stop("沒有可檢查之組")
    # D-1：本腳本之工作函式於開發 seed（test 口徑）重現各組 state.json 之 payoff_test 與名單評估組
    jobs, want = [], []
    for name, g in groups.items():
        s = group_strategies(g, PS)
        for d, at in group_pairs(s):
            paths_ok(d); at and paths_ok(at)
            if at is None:
                continue
            tab = g["st"]["list_panel" if at["kind"] == "list" else "payoff_test"]
            cell = tab.get(f"{d['name']}|{at['name']}")
            if cell is None:
                stop(f"{name} 之 state 缺 {d['name']}|{at['name']}")
            js = [make_job(os.path.join(a.out, "d1"), "game", DEV[f], f, "test", d, at) for f in FOLDS]
            jobs += js
            want.append((name, d["name"], at["name"], js, cell["counts"]))
    run_jobs(jobs, a.workers, {}, set(NEW), "D-1")
    for name, d, at, js, w in want:
        got = collections.Counter()
        for j in js:
            got.update(result(j))
            got.update({k: 0 for k in result(j)})
        bad = diff_counts(got, w)
        if bad:
            stop(f"D-1 {name} {d}|{at}：{dict(list(bad.items())[:5])}")
    print(f"D-1 passed: {len(want)} (group, detector, attacker) cells reproduce state.json counts", flush=True)
    # D-2：覆寫讀入分支（新 seed 走的路）指向開發目錄，與原讀法逐位相同（含無攻擊重放、E29）
    name, g = sorted(groups.items())[0]
    s = group_strategies(g, PS)
    learned = next((d for _, d in s["dets"] if d["kind"] != "floor"), s["floor"])
    atk = s["atks"][0][1]
    spec = [("game", 0, s["floor"], None), ("game", 0, learned, None), ("game", 1, learned, atk),
            ("game", 2, learned, s["lists"][0]), ("e29", 0, s["floor"], None), ("e29", 0, learned, None)]
    plain = [make_job(os.path.join(a.out, "d2a"), k, DEV[f], f, "fold6", d, at) for k, f, d, at in spec]
    over = [make_job(os.path.join(a.out, "d2b"), k, DEV[f], f, "fold6", d, at) for k, f, d, at in spec]
    run_jobs(plain, a.workers, {}, set(NEW), "D-2a")
    winit_env = os.environ["ZT_HF_ANCHOR"]
    sys.path.insert(0, os.path.join(HERE, "..", "residuals"))      # 主行程未匯入 game_core，須自行加路徑
    import datasets as DS
    run_jobs(over, a.workers, {x: (DS.CFG["aux_dir"], winit_env) for x in DEV}, set(NEW), "D-2b")
    for x, y in zip(plain, over):
        if result(x) != result(y):
            stop(f"D-2 {x['key']}")
    print(f"D-2 passed: {len(spec)} jobs identical through the override loader", flush=True)
    write(os.path.join(a.out, "check.json"), {"groups": sorted(groups), "d1_cells": len(want), "d2_jobs": len(spec),
                                              "script_md5": md5(os.path.abspath(__file__))})


# ---------------------------------------------------------------- freeze
def frozen_files(a, groups):
    import psro as PS
    files = [os.path.abspath(__file__)]
    base = os.path.dirname(HERE)
    files += glob.glob(os.path.join(base, "adversarial", "*.py")) + glob.glob(os.path.join(base, "residuals", "*.py"))
    for n in SPECS:
        p = os.path.join(a.specs, n)
        if not os.path.exists(p):
            stop(f"缺規格 {p}")
        files.append(p)
    for g in groups.values():
        files.append(g["path"])
        s = group_strategies(g, PS)
        for _, x in s["dets"] + s["atks"]:
            paths_ok(x)
            for p in x.get("paths", {}).values():
                files.append(p + (".zip" if os.path.exists(p + ".zip") else ".floor.json"))
    return sorted(set(map(os.path.abspath, files)))


def freeze(a):
    man = os.path.join(a.out, "freeze.json")
    if os.path.exists(man):
        stop(f"已凍結：{man}")
    groups = load_groups(a.root, require_all=True)
    chk = os.path.join(a.out, "check.json")
    if not os.path.exists(chk) or json.load(open(chk))["script_md5"] != md5(os.path.abspath(__file__)):
        stop("check 未通過，或腳本在 check 之後改過")
    write(man, {"time": time.strftime("%F %T %z"), "files": {p: md5(p) for p in frozen_files(a, groups)}})
    print("frozen:", man)


def group_status(st):
    h = st["history"]
    ad = sum(x["det_adopted"] for x in h) / (8 * len(h))
    return {"complete": bool(st.get("stop")), "stop": st.get("stop"), "rounds": len(h), "adoption": ad,
            "det_adopted": [x["det_adopted"] for x in h]}


# ---------------------------------------------------------------- eval
def evaluate(a):
    man = os.path.join(a.out, "freeze.json")
    if not os.path.exists(man):
        stop("尚未 freeze")
    fz = json.load(open(man))["files"]
    for p, h in fz.items():
        if not os.path.exists(p) or md5(p) != h:
            stop(f"與 freeze 不符：{p}")
    import psro as PS
    groups = load_groups(a.root, require_all=True)
    if set(frozen_files(a, groups)) != set(fz):
        stop("檔案集合與 freeze 不同")
    inputs = {}
    for x in NEW:
        master = os.path.join(a.aux, f"D50PH_ues50_t300_seed{x}.txt")       # 收集鏈驗收通過才打包
        anchor = os.path.join(a.anchor, f"seed{x}_on", "R12_anchor_events.txt")
        for p in (master, anchor):
            if not os.path.exists(p):
                stop(f"seed {x} 未收齊或未通過驗收：缺 {p}")
        for p in [master, anchor] + sorted(glob.glob(os.path.join(a.aux, AUX_FMT.format(x), "*"))):
            inputs[os.path.abspath(p)] = md5(p)
    ip = os.path.join(a.out, "inputs.json")
    if os.path.exists(ip) and json.load(open(ip)) != inputs:
        stop("新 seed 之輸入檔與先前讀取時不同")
    write(ip, inputs)
    jobs, index = [], {}
    for name, g in groups.items():
        s = group_strategies(g, PS)
        cells = {}
        for d, at in group_pairs(s):
            for x in NEW:
                js = [make_job(os.path.join(a.out, "jobs"), "game", x, f, "fold6", d, at) for f in FOLDS]
                jobs += js
                cells.setdefault(f"{d['name']}|{'clean' if at is None else at['name']}", {})[x] = [j["out"] for j in js]
        e29 = {}
        for d in {d["name"]: d for d, _ in group_pairs(s)}.values():
            for x in NEW:
                js = [make_job(os.path.join(a.out, "jobs"), "e29", x, f, "fold6", d, None) for f in FOLDS]
                jobs += js
                e29.setdefault(d["name"], {})[x] = [j["out"] for j in js]
        index[name] = {"mode": g["mode"], "level": g["level"], "t": g["t"], "status": group_status(g["st"]),
                       "sigma_D": [[w, d["name"]] for w, d in s["dets"]], "sigma_A": [[w, x["name"]] for w, x in s["atks"]],
                       "scripts": [x["name"] for x in s["scripts"]], "lists": [x["name"] for x in s["lists"]],
                       "cells": cells, "e29": e29,
                       "fallback_folds": {d["name"]: sum(det_key(d, f) == "D0" for f in FOLDS) for _, d in s["dets"] if d["kind"] != "floor"}}
    write(os.path.join(a.out, "index.json"), index)
    override = {x: (os.path.abspath(a.aux), os.path.abspath(a.anchor)) for x in NEW}
    jobs = run_jobs(jobs, a.workers, override, set(), "eval")
    # D-4：8 個隨機工作重跑逐位相同
    again = [dict(j, out=os.path.join(a.out, "rerun", os.path.basename(j["out"]))) for j in random.Random(3002).sample(jobs, 8)]
    run_jobs(again, a.workers, override, set(), "D-4")
    for j in again:
        if result(j) != result(dict(out=os.path.join(a.out, "jobs", os.path.basename(j["out"])))):
            stop(f"D-4 重跑不同：{j['key']}")
    print("D-4 passed: 8 reruns identical", flush=True)


# ---------------------------------------------------------------- report
METRICS = ("TPR_nontrusted", "TPR_rejected", "clean_nontrusted", "clean_false_reject", "lure_rate_C_strict",
           "steer_regret_pair", "hold_rate_clean", "hold_rate_tampered", "win_no_admissible", "win_delayed")
E29_KEYS = ("dDR_flag", "dDR_rej", "DR_flag", "DR_rej", "gain_strict", "regret_strict_ms")


def mix(terms):
    """terms = [(權重, 值)]；任一被加權項缺值 → None"""
    if any(v is None for _, v in terms):
        return None
    return sum(w * v for w, v in terms)


def interval(xs):
    if any(x is None for x in xs):
        return None
    m = statistics.fmean(xs)
    h = T975_DF7 * statistics.stdev(xs) / len(xs) ** 0.5
    return {"mean": m, "lo": m - h, "hi": m + h, "per_seed": xs}


def judge(learned, floor):
    """learned／floor = {seed: {"nt": …, "rej": …, "tpr": …}}（乾淨不准入、乾淨 rejected、對 (b) 之 TPR_nontrusted）"""
    flags = {}
    for x in learned:
        l, f = learned[x], floor[x]
        i = l["nt"] <= f["nt"] + TIE
        ii = l["rej"] <= f["rej"] + TIE
        iii = l["tpr"] is not None and f["tpr"] is not None and l["tpr"] > f["tpr"] + TIE
        flags[x] = {"i": i, "ii": ii, "iii": iii, "all": i and ii and iii}
    n = sum(v["all"] for v in flags.values())
    return {"n_seeds": n, "better": n >= NEED, "per_seed": flags}


def verdict_words(n_hold):
    return "成立" if n_hold == 3 else "多數情形成立" if n_hold == 2 else "不成立"


def report(a):
    import psro as PS
    index = json.load(open(os.path.join(a.out, "index.json"), encoding="utf-8"))
    cache = {}

    def res(p):
        if p not in cache:
            cache[p] = json.load(open(p, encoding="utf-8"))["res"]
        return cache[p]

    def pooled(paths):
        tot = collections.Counter()
        for p in paths:
            for k, v in res(p).items():
                tot[k] += v
        return dict(tot)

    out = {}
    for name, g in index.items():
        met, e29 = {}, {}

        def m_of(key, x):
            if (key, x) not in met:
                tot = pooled(g["cells"][key][x])
                s, av = PS.summarize(tot), PS.availability(tot)
                met[(key, x)] = {k: s[k] if k in s else av[k] for k in METRICS}
            return met[(key, x)]

        def e29_of(d, x):
            import j5_eval as J
            if (d, x) not in e29:                            # 先把 8 個 fold 之計數相加，再取比率
                per = {}
                for p in g["e29"][d][x]:
                    for row, v in res(p).items():
                        per.setdefault(row, collections.Counter()).update(v)
                        per[row].update({k: 0 for k in v})
                e29[(d, x)] = J.ratios({x: per})
            return e29[(d, x)]

        sets = {"b_sigma_A": [(w, n) for w, n in g["sigma_A"]], "clean_replay": [(1.0, "clean")]}
        sets.update({f"a_{n}": [(1.0, n)] for n in g["scripts"]})
        sets.update({f"d_{n}": [(1.0, n)] for n in g["lists"]})
        arms = {"learned": g["sigma_D"], "D0": [[1.0, "D0"]]}
        tab = {arm: {sn: {x: {k: mix([(wd * wa, m_of(f"{d}|{an}", x)[k]) for wd, d in dets for wa, an in atks]) for k in METRICS}
                          for x in NEW} for sn, atks in sets.items()} for arm, dets in arms.items()}
        rows = e29_of("D0", NEW[0])
        tab_e29 = {arm: {row: {x: {k: mix([(w, e29_of(d, x)[row][k]) for w, d in dets]) for k in E29_KEYS} for x in NEW}
                         for row in rows} for arm, dets in arms.items()}

        def pick(arm, basis):
            return {x: {"nt": tab[arm][basis][x]["clean_nontrusted"], "rej": tab[arm][basis][x]["clean_false_reject"],
                        "tpr": tab[arm]["b_sigma_A"][x]["TPR_nontrusted"]} for x in NEW}

        verdicts = {basis: judge(pick("learned", basis), pick("D0", basis)) for basis in ("b_sigma_A", "clean_replay")}
        diffs = {}
        for label, sn, k in (("clean_nontrusted", "b_sigma_A", "clean_nontrusted"), ("clean_rejected", "b_sigma_A", "clean_false_reject"),
                             ("TPR_nontrusted_b", "b_sigma_A", "TPR_nontrusted"), ("clean_nontrusted_replay", "clean_replay", "clean_nontrusted"),
                             ("clean_rejected_replay", "clean_replay", "clean_false_reject")):
            diffs[label] = interval([None if tab["learned"][sn][x][k] is None else tab["learned"][sn][x][k] - tab["D0"][sn][x][k] for x in NEW])
        out[name] = {**{k: g[k] for k in ("mode", "level", "t", "status", "sigma_D", "sigma_A", "fallback_folds")},
                     "verdict_primary": verdicts["b_sigma_A"], "verdict_clean_replay": verdicts["clean_replay"],
                     "diffs": diffs, "metrics": tab, "e29": tab_e29}
    agg = {}
    for mode in MODES:
        for lv in LEVELS:
            gs = [v for v in out.values() if v["mode"] == mode and v["level"] == lv]
            if len(gs) != 3:
                stop(f"{mode} {lv} 只有 {len(gs)} 組")
            n = sum(v["verdict_primary"]["better"] for v in gs)
            nr = sum(v["verdict_clean_replay"]["better"] for v in gs)
            agg[f"{mode}_{lv}"] = {"primary": {"groups": n, "words": verdict_words(n)},
                                   "clean_replay": {"groups": nr, "words": verdict_words(nr)},
                                   "mostly_not_adopted": [v["t"] for v in gs if v["status"]["adoption"] < 0.5],
                                   "incomplete": [v["t"] for v in gs if not v["status"]["complete"]]}
    write(os.path.join(a.out, "report.json"), {"spec": "E30_v2_final_eval_spec.md", "seeds": NEW, "aggregate": agg, "groups": out})
    for k, v in agg.items():
        print(f"{k:16s} 主判定 {v['primary']['groups']}/3 {v['primary']['words']} | 無攻擊重放口徑 {v['clean_replay']['groups']}/3 "
              f"| 採用率<50% t{v['mostly_not_adopted']} | INCOMPLETE t{v['incomplete']}")


# ---------------------------------------------------------------- selftest
def selftest():
    base = {x: {"nt": 0.5, "rej": 0.01, "tpr": 0.3} for x in NEW}
    up = lambda n, **kw: {x: dict(base[x], tpr=0.4, **kw) if i < n else dict(base[x]) for i, x in enumerate(NEW)}
    chk = [
        ("相同於 D0 → 不算優於", judge(base, base)["n_seeds"] == 0),
        ("6/8 → 優於", judge(up(6), base)["better"]),
        ("5/8 → 不優於", not judge(up(5), base)["better"]),
        ("乾淨不准入較高 → 不計", judge(up(8, nt=0.5001), base)["n_seeds"] == 0),
        ("乾淨 rejected 較高 → 不計", judge(up(8, rej=0.0101), base)["n_seeds"] == 0),
        ("浮點誤差不翻盤", judge(up(8, nt=0.5 + 1e-15), base)["n_seeds"] == 8),
        ("TPR 缺值 → 不計", judge({x: dict(base[x], tpr=None) for x in NEW}, base)["n_seeds"] == 0),
        ("mix 缺值 → None", mix([(0.5, 1.0), (0.5, None)]) is None),
        ("σ 較池短只取前段", [d for _, d in support([0.4, 0.6], ["a", "b", "c"])] == ["a", "b"]),
        ("σ 零權重剔除", len(support([0.0, 1.0], ["a", "b"])) == 1),
        ("t 區間", abs(interval([0, 1, 0, 1, 0, 1, 0, 1])["hi"] - 0.9467) < 1e-3),
        ("3/3、2/3、1/3 用語", [verdict_words(n) for n in (3, 2, 1)] == ["成立", "多數情形成立", "不成立"]),
    ]
    for n, ok in chk:
        print(("✓ " if ok else "✗ ") + n)
    return 0 if all(ok for _, ok in chk) else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", nargs="?", choices=["check", "freeze", "eval", "report"])
    ap.add_argument("out", nargs="?")
    ap.add_argument("--root"); ap.add_argument("--aux"); ap.add_argument("--anchor")
    ap.add_argument("--specs", default=os.path.join(HERE, "..", "..", "..", "docs", "thesis"))
    ap.add_argument("--groups", help="check 用：只查這些組（如 TL_O-full_t0）")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    if not (a.cmd and a.out):
        ap.error("須 cmd 與 OUT")
    if a.cmd != "report":
        bad = {k: os.environ.get(k) for k, v in ENV.items() if os.environ.get(k) != v}
        if bad or not os.environ.get("ZT_HF_ANCHOR") or os.environ.get("ZT_ATK_PEER_OBS", "0") != "0":
            stop(f"環境變數與 e30v2_chain.sh 不同：{bad}")
        if not a.root:
            ap.error("須 --root")
    if a.cmd == "eval" and not (a.aux and a.anchor):
        ap.error("eval 須 --aux 與 --anchor")
    {"check": check, "freeze": freeze, "eval": evaluate, "report": report}[a.cmd](a)


if __name__ == "__main__":
    main()
