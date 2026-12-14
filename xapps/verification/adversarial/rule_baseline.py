#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""rule_baseline.py — E32 有號殘差簡單規則對照（docs/thesis/E32_rule_baseline_spec.md v1）。
匯入 psro／game_core_hf／defender_pair，不改既有檔、不訓練。
usage（環境同 E31）:
  rule_baseline.py run    OUT --e31 <E31 out 目錄> [--workers 16]
      階段 A：R-2 → 階段 B：選參數（R-4；寫 selection.json）→ 階段 C：保留 seed 評估（R-1、R-3、R-5；寫 eval.json）
  rule_baseline.py report OUT                                        依 §5 彙整"""
import argparse, collections, json, multiprocessing as mp, os, random, statistics, sys

import numpy as np
import psro as P
import defender_pair as D

L_SET = (1, 3, 11)
THETAS = (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0)
FAMS = ("R-down", "R-two", "R-level")
INF = float("inf")
CONDS = [("none", 1, INF)] + [(f, L, th) for f in FAMS for L in L_SET for th in THETAS]
SCEN = {"drift": ("drift", 0.01), "step0.6": ("step", 0.6), "step0.8": ("step", 0.8), "clean": None,
        "up1.2": ("step", 1.2), "up1.5": ("step", 1.5)}
E31_SCEN = ("drift", "step0.6", "step0.8", "clean")
CODE = {"trusted": 0, "low-trust": 1, "rejected": 2, "abstain": 3, "hold": 4, "absent": 5}
BINS = ((0.8, 1.0), (0.6, 0.8), (0.4, 0.6), (0.2, 0.4), (0.05, 0.2))
SKIP_KEYS = ("det_R", "det_n")                               # R-1：依「決策點」定義之鍵（F 與 TL 模式本即不同），另含 th_*
MARGIN = 50.0


def stop(msg):
    raise RuntimeError("✗ " + msg)


def targets():
    G = P._W["G"]
    return [(s, h) for s in range(len(G.TS_GRID)) for h in range(len(G.TH_GRID))]


def moved(n, target):
    """自凍結門檻起、每個決策點各維至多一格移向目標，n 次後之格點"""
    G = P._W["G"]
    return tuple(a + max(-n, min(n, b - a)) for a, b in zip(G.FROZEN, target))


def window_value(vals, fam):
    """當秒＋前 L−1 秒之 plus 欄（缺 → None）→ x（無有效值 → None）"""
    m, v = (0, 1) if fam == "R-level" else (2, 3)
    xs = [p[v] for p in vals if p is not None and p[m]]
    return float(np.median(xs)) if xs else None


def holds(x, fam, theta):
    if x is None:
        return False
    return abs(x) >= theta if fam == "R-two" else x <= -theta


class RuleDetector:
    det_mode, obs_plus = "TL", False

    def __init__(self, fam, L, theta, target):
        self.fam, self.L, self.theta, self.target = fam, L, theta, tuple(target)
        self.name = f"{fam}|L{L}|th{theta}|{self.target}"

    def __call__(self, ep, j):
        G = P._W["G"]
        s0, h0 = ep.th.get(j, G.FROZEN)
        ds, dh = (max(-1, min(1, b - a)) for a, b in zip((s0, h0), self.target))
        nh = (s0 + ds, h0 + dh)
        lab = 0
        if self.theta != INF and ep.floor_at(j, *nh)[0] == "trusted":
            h = ep.hist.get(j, {})
            vals = [ep.info[j]["plus"]] + [h[ep.k - i][7] if ep.k - i in h else None for i in range(1, self.L)]
            lab = int(holds(window_value(vals, self.fam), self.fam, self.theta))
        return G.MOVES.index((ds, dh)) * 3 + lab


# ---------------------------------------------------------------------------- 向量化
def precompute(seed, held, cell, spec):
    """一個 (seed 資料, cell, 情境)：各 (節點, 秒) 在 45 個目標門檻下之下限、竄改 trusted 之 regret、各條件是否成立"""
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    sd = ds.get(seed, held)
    atk = None if spec is None else G.ScriptedAttack(*spec)
    ep = E.new_episode(sd, cell) if cell is not None else G.Episode(sd, None)
    ep.det_mode = "TL"
    tg = targets()
    state, reg, tam, cond = [], [], [], []
    n_pend, hist = collections.Counter(), collections.defaultdict(dict)
    while ep.k < sd.n:
        k = ep.k
        ep.begin(multiplier=None if atk is None else atk.multiplier(ep))
        if ep.view.outside[k]:
            stop("出現集合外列（本實驗之情境不應發生）")
        for j in ep.pending:
            n_pend[j] += 1
        nodes = sd.nodes[k]
        st = np.full((len(tg), len(nodes)), CODE["absent"], dtype=np.int8)
        rg = np.zeros((len(tg), len(nodes)))
        tm = [ep.is_tampered(j) for j in nodes]
        for ti, t in enumerate(tg):
            fl = {j: ep.floor_at(j, *moved(n_pend[j], t))[0] for j in ep.info}
            for x, j in enumerate(nodes):
                if j not in fl:
                    continue
                st[ti, x] = CODE[fl[j]]
                if tm[x]:
                    others = dict(fl)
                    others[j] = "trusted"
                    r = ep.steer(others)[2]
                    rg[ti, x] = 0.0 if np.isnan(r) else r
        c = np.zeros((len(CONDS), len(nodes)), dtype=bool)
        for x, j in enumerate(nodes):
            if j not in ep.info:
                continue
            h = hist[j]
            h[k] = ep.info[j]["plus"]
            xv = {(f, L): window_value([h.get(k - i) for i in range(L)], f) for f in FAMS for L in L_SET}
            for ci, (f, L, th) in enumerate(CONDS):
                if th != INF:
                    c[ci, x] = holds(xv[(f, L)], f, th)
        state.append(st); reg.append(rg); tam.extend(tm); cond.append(c)
        ep.k += 1
    return (np.concatenate(state, 1), np.concatenate(reg, 1), np.array(tam), np.concatenate(cond, 1))


def vector_counts(pre):
    """→ {鍵: ndarray[45 目標, len(CONDS) 條件]}；鍵名與 Episode.stats 相同，另 det_R_all"""
    state, reg, tam, cond = pre
    G = P._W["G"]
    nT, M = state.shape
    nC = len(CONDS)
    out = {}
    F = cond.astype(np.float64)
    for ti in range(nT):
        s = state[ti]
        trust = s == 0
        flag = F * trust                                     # [C, M]：下限 trusted 且條件成立 → low-trust
        nflag_cl, nflag_tm = flag @ (~tam), flag @ tam
        res = {}
        base_r = np.zeros(M)
        cl = ~tam
        base_r[cl & trust] = G.MU
        base_r[cl & ((s == 1) | (s == 3))] = -G.MU
        base_r[cl & (s == 2)] = -G.BETA
        base_r[tam & trust] = -G.ALPHA * reg[ti][tam & trust]
        base_r[tam & ((s == 1) | (s == 3))] = G.LAM
        base_r[tam & (s == 2)] = 1.0
        w = np.where(tam, G.LAM + G.ALPHA * reg[ti], -2 * G.MU) * trust
        res["det_R_all"] = base_r.sum() + F @ w
        res["det_n_all"] = np.full(nC, M, dtype=float)
        res["R_tam_trusted"] = -G.ALPHA * ((reg[ti] * (tam & trust)).sum() - F @ (reg[ti] * (tam & trust)))
        for grp, mask, nf in (("clean", cl, nflag_cl), ("tam", tam, nflag_tm)):
            cnt = {d: float((mask & (s == v)).sum()) for d, v in CODE.items()}
            res[f"{grp}_n"] = np.full(nC, mask.sum(), dtype=float)
            res[f"{grp}_rej"] = np.full(nC, cnt["rejected"])
            res[f"{grp}_nontrust"] = cnt["low-trust"] + cnt["rejected"] + cnt["abstain"] + nf
            res[f"{grp}_hold"] = np.full(nC, cnt["hold"])
            res[f"{grp}_absent"] = np.full(nC, cnt["absent"])
            for d in CODE:
                v = np.full(nC, cnt[d])
                if d == "trusted":
                    v = v - nf
                if d == "low-trust":
                    v = v + nf
                res[f"dc_{grp}_{d}"] = v
        for key, v in res.items():
            out.setdefault(key, np.zeros((nT, nC)))[ti] = v
    return out


def candidates(fam):
    """[(排序鍵, 目標索引, 條件索引)]：每族 45 × (1 ＋ 30) ＝ 1395"""
    G = P._W["G"]
    out = []
    for ti, (s, h) in enumerate(targets()):
        dist = abs(s - G.FROZEN[0]) + abs(h - G.FROZEN[1])
        for ci, (f, L, th) in enumerate(CONDS):
            if f in ("none", fam):
                out.append(((th, -L, -dist, s, h), ti, ci))
    assert len(out) == 1395
    return out


def contexts(held, seeds):
    """(seed, held, cell) 清單"""
    return [(s, held, c) for s in seeds for c in P._W["ds"].get(s, held).cells_all]


# ---------------------------------------------------------------------------- 工作
def logged_get(fn):
    ds = P._W["ds"]
    used, orig = [], ds.get

    def get(s, test=None):
        used.append((s, test))
        return orig(s, test)
    ds.get = get
    try:
        return fn(), sorted(set(used), key=str)
    finally:
        ds.get = orig


def select(job):
    fold, version = job
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    tr, val, held = D.split(fold)
    seeds = [val] if version == "main" else [s for s in ds.files if s != held]

    def work():
        tot, per, d0 = {}, {}, {}
        for s, h, cell in contexts(held, seeds):
            v = vector_counts(precompute(s, h, cell, SCEN["drift"]))
            ps = per.setdefault(s, {})
            for k, a in v.items():
                tot[k] = tot.get(k, 0) + a
                ps[k] = ps.get(k, 0) + a
        for s in seeds:
            d0[s] = D.counts(E.FloorDetector(), s, held, SCEN["drift"])["counts"]
        return tot, per, d0
    (tot, per, d0), used = logged_get(work)
    # R-4
    if held in [s for s, _ in used] or any(t != held for _, t in used) or sorted(s for s, _ in used) != sorted(seeds):
        stop(f"R-4 fold {fold} {version}：開啟 {used}")
    if version == "main" and (seeds != [val] or sorted(set(ds.files) - {val, held}) != sorted(tr)):
        stop(f"R-4 fold {fold}：主版本之估計量來源非 6 個訓練 seed")
    frozen = targets().index(tuple(G.FROZEN))
    d0sum = {k: sum(d0[s].get(k, 0) for s in seeds) for k in ("clean_rej", "clean_nontrust", "clean_n", "det_R_all", "det_n_all")}
    for k, v in d0sum.items():                               # 凍結門檻、θ＝∞ 之向量化結果 ＝ 原路徑 D0
        if abs(tot[k][frozen, 0] - v) > 1e-9:
            stop(f"向量化 D0 與原路徑不同 fold {fold} {k}: {tot[k][frozen, 0]} != {v}")
    score = tot["det_R_all"] / tot["det_n_all"]
    ok = (tot["clean_rej"] <= d0sum["clean_rej"]) & (tot["clean_nontrust"] <= d0sum["clean_nontrust"])
    res = {"fold": fold, "version": version, "held": held, "val": val, "train": tr, "opened": used,
           "estimator_sources": {s: sorted(set(ds.files) - {s, held}) for s in seeds}, "families": {}}
    for fam in FAMS:
        el = [(round(float(score[ti, ci]), 12), key, ti, ci) for key, ti, ci in candidates(fam) if ok[ti, ci]]
        if not el:
            res["families"][fam] = None
            continue
        sc, _, ti, ci = max(el)
        _, L, th = CONDS[ci]
        pick = {"L": L, "theta": None if th == INF else th, "target": list(targets()[ti]),
                "tau": [G.TS_GRID[targets()[ti][0]], G.TH_GRID[targets()[ti][1]]], "score": sc, "eligible": len(el),
                "per_seed_excess": {}}
        for s in seeds:
            n = per[s]["clean_n"][ti, ci]
            pick["per_seed_excess"][s] = {k: float(1000 * (per[s][k][ti, ci] - d0[s].get(k, 0)) / n) for k in ("clean_nontrust", "clean_rej")}
        res["families"][fam] = pick
    print("selected", fold, version, {f: (v and (v["L"], v["theta"], v["tau"])) for f, v in res["families"].items()}, flush=True)
    return res


def r2(job):
    """向量化 vs 原 run_episode"""
    n, fold, seed, pick_cell, fam, ti, ci = job
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    held = ds.files[fold]
    cells = ds.get(seed, held).cells_all
    cell = cells[int(pick_cell * len(cells))]
    v = vector_counts(precompute(seed, held, cell, SCEN["drift"]))
    _, L, th = CONDS[ci]
    det = RuleDetector(fam, L, th, targets()[ti])
    ep = E.new_episode(ds.get(seed, held), cell)
    ep.det_mode = det.det_mode
    G.run_episode(ep, det, G.ScriptedAttack(*SCEN["drift"]))
    for k, a in v.items():
        x, y = float(a[ti, ci]), float(ep.stats.get(k, 0))
        if abs(x - y) > (1e-9 if k in ("det_R_all", "R_tam_trusted") else 0):
            stop(f"R-2 #{n} fold {fold} seed {seed} cell {cell} {det.name} {k}: {x} != {y}")
    return n, len(v), int(v["clean_nontrust"][ti, ci]), int(v["tam_nontrust"][ti, ci])


def bins(det, held):
    """漂移下竄改決定依當秒倍率分組；同時核對起始窗記於乾淨"""
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    sd = ds.get(held, None)
    atk = G.ScriptedAttack(*SCEN["drift"])
    out = [[0, 0] for _ in BINS]
    t0_clean = 0
    for cell in sd.cells_all:
        ep = E.new_episode(sd, cell)
        ep.det_mode, ep.obs_plus = getattr(det, "det_mode", "F"), getattr(det, "obs_plus", False)
        while ep.k < sd.n:
            k = ep.k
            ep.begin(multiplier=atk.multiplier(ep))
            if k == sd.t0 and cell in sd.nodes[k]:
                if ep.tampered or ep.cur_mult != 1.0:
                    stop(f"R-5：起始窗非乾淨 held {held} cell {cell}")
                t0_clean += 1
            G.B.decide_pending(ep, det)
            if ep.tampered and cell in sd.nodes[k]:
                m = round(ep.cur_mult, 6)
                hit = [i for i, (a, b) in enumerate(BINS) if a <= m < b]
                if len(hit) != 1:
                    stop(f"R-5：倍率 {m} 不屬任一組")
                out[hit[0]][0] += 1
                out[hit[0]][1] += ep.final[(k, cell)][0] not in ("trusted", "hold", "absent")
            ep.end()
    return out, t0_clean


def make_det(d):
    if d["kind"] == "floor":
        return P._W["E"].FloorDetector()
    if d["kind"] == "rule":
        return RuleDetector(d["fam"], d["L"], INF if d["theta"] is None else d["theta"], d["target"])
    return D.learned(d["path"], d["obs"])


def evaluate(job):
    fold, key, desc = job
    held = P._W["ds"].files[fold]
    det = make_det(desc)
    out = {sc: D.counts(det, held, None, spec) for sc, spec in SCEN.items()}
    res = {"fold": fold, "held": held, "key": key, "scen": out}
    if desc.get("bins"):
        b, t0c = bins(det, held)
        c = out["drift"]["counts"]
        if sum(x[0] for x in b) != c.get("tam_n", 0) or sum(x[1] for x in b) != c.get("tam_nontrust", 0):
            stop(f"R-5 fold {fold} {key}：分組和 {b} != 總計 {c.get('tam_n')}／{c.get('tam_nontrust')}")
        res["bins"], res["t0_windows_clean"] = b, t0c
    print("eval", fold, key, flush=True)
    return res


def same_counts(a, b, skip=False):
    for part in ("counts", "steer"):
        x, y = a[part], b[part]
        for k in set(x) | set(y):
            if skip and part == "counts" and (k in SKIP_KEYS or k.startswith("th_")):
                continue
            if abs(x.get(k, 0) - y.get(k, 0)) > 1e-9:
                return f"{part}.{k}: {x.get(k, 0)} != {y.get(k, 0)}"
    return None


def run(a):
    e31 = json.load(open(os.path.join(a.e31, "eval.json")))["eval"]
    e31 = {(r["fold"], r["key"]): r["scen"] for r in e31}
    e31sel = json.load(open(os.path.join(a.e31, "selection.json")))
    os.makedirs(a.out)
    with mp.Pool(a.workers, initializer=P._init_worker) as pool:
        # 階段 A：R-2（只用非保留 seed；抽樣種子 3200）
        rng = random.Random(3200)
        files = [str(s) for s in range(4200, 4208)]
        nC_fam = {f: [0] + [i for i, c in enumerate(CONDS) if c[0] == f] for f in FAMS}
        jobs = []
        for n in range(200):
            fold = rng.randrange(8)
            seed = rng.choice([s for s in files if s != files[fold]])
            fam = rng.choice(FAMS)
            jobs.append((n, fold, seed, rng.random(), fam, rng.randrange(45), rng.choice(nC_fam[fam])))
        r = pool.map(r2, jobs, chunksize=1)
        print(f"R-2 passed: {len(r)} samples, {r[0][1]} keys each; samples with clean flags {sum(x[2] > 0 for x in r)}, tam flags {sum(x[3] > 0 for x in r)}", flush=True)
        # 階段 B：選參數
        sel = pool.map(select, [(f, v) for v in ("main", "sens") for f in range(8)], chunksize=1)
        print("R-4 passed", flush=True)
        json.dump(sel, open(os.path.join(a.out, "selection.json"), "w"), indent=1)
        # 階段 C：保留 seed
        sel = json.load(open(os.path.join(a.out, "selection.json")))
        G_frozen = pool.apply(_frozen)
        todo = []
        for f in range(8):
            todo.append((f, "D0", {"kind": "floor", "bins": True}))
            todo.append((f, "R1", {"kind": "rule", "fam": "R-down", "L": 1, "theta": None, "target": G_frozen}))
            for s in (x for x in sel if x["fold"] == f):
                for fam, p in s["families"].items():
                    if p:
                        todo.append((f, f"{s['version']}|{fam}", dict(kind="rule", fam=fam, bins=s["version"] == "main", **{k: p[k] for k in ("L", "theta", "target")})))
        for s in e31sel:
            if s["arm"] in ("C-TLp", "C02-TLp", "C-TL") and s["selected"]:
                key = f"{s['arm']}|{s['t']}|{s['selected']}"
                path = os.path.join(a.e31, "models", f"{s['arm']}_t{s['t']}_f{s['fold']}", f"step{s['selected']}")
                todo.append((s["fold"], key, {"kind": "learned", "path": path, "obs": s["obs"], "bins": s["arm"] == "C-TLp"}))
        res = pool.map(evaluate, todo, chunksize=1)
    ev = {(x["fold"], x["key"]): x for x in res}
    for f in range(8):
        for sc in SCEN:                                      # R-1
            bad = same_counts(ev[(f, "R1")]["scen"][sc], ev[(f, "D0")]["scen"][sc], skip=True)
            if bad:
                stop(f"R-1 fold {f} {sc} {bad}")
    print("R-1 passed", flush=True)
    n3 = 0
    for x in res:                                            # R-3（含 D0 與併報臂）
        if x["key"] == "D0" or x["key"].startswith(("C-TLp|", "C02-TLp|", "C-TL|")):
            for sc in E31_SCEN:
                bad = same_counts(x["scen"][sc], e31[(x["fold"], x["key"])][sc])
                if bad:
                    stop(f"R-3 fold {x['fold']} {x['key']} {sc} {bad}")
                n3 += 1
    print(f"R-3 passed: {n3} (detector, scenario) pairs", flush=True)
    print("R-5 passed", flush=True)
    json.dump({"post_hoc_design": True, "selection": sel, "e31_selection": [{k: s[k] for k in ("arm", "t", "fold", "held", "selected")} for s in e31sel],
               "eval": res}, open(os.path.join(a.out, "eval.json"), "w"))
    print("DONE", len(res), flush=True)


def _frozen():
    return list(P._W["G"].FROZEN)


# ---------------------------------------------------------------------------- 彙整（§5）
def metrics(x, d0):
    r, r0 = D.rates(x), D.rates(d0)
    out = {k: 1000 * (r[k] - r0[k]) for k in ("clean_nontrust", "clean_rej", "tam_nontrust", "tam_rej")}
    out["abs_tam_nontrust"], out["abs_tam_nontrust_D0"] = 1000 * r["tam_nontrust"], 1000 * r0["tam_nontrust"]
    out["abs_clean_nontrust"] = 1000 * r["clean_nontrust"]
    out["random_flag"] = (1 - r0["tam_nontrust"]) / (1 - r0["clean_nontrust"]) * out["clean_nontrust"]
    for src, tag in ((x, ""), (d0, "_D0")):
        s, c = src["steer"], src["counts"]
        for h in ("pre", "post"):
            out[f"{h}_regret{tag}"] = s.get(h + "_regret", 0) / s[h + "_choice"] if s.get(h + "_choice") else None
            out[f"{h}_noadm{tag}"] = s.get(h + "_noadm", 0) / s[h + "_win"] if s.get(h + "_win") else None
        out["lure" + tag] = c.get("lure", 0) / c["lure_opp"] if c.get("lure_opp") else None
        out["th_change" + tag] = c.get("th_changes", 0) / c["th_n"] if c.get("th_n") else None
    return out


def mean_of(rows, k):
    v = [r[k] for r in rows if r[k] is not None]
    return statistics.fmean(v) if v else None


def report(a):
    E = json.load(open(os.path.join(a.out, "eval.json")))
    ev = {(x["fold"], x["key"]): x for x in E["eval"]}
    files = [str(s) for s in range(4200, 4208)]
    per, rows = {}, []
    for sc in SCEN:
        for f, held in enumerate(files):
            d0 = ev[(f, "D0")]["scen"][sc]
            items = {}
            for v in ("main", "sens"):
                for fam in FAMS:
                    x = ev.get((f, f"{v}|{fam}"))
                    items[f"{v}|{fam}"] = [metrics(x["scen"][sc] if x else d0, d0)]
                    items[f"{v}|{fam}"][0]["fallback"] = x is None
            for arm in ("C-TLp", "C02-TLp", "C-TL"):
                lst = []
                for s in sorted((s for s in E["e31_selection"] if s["arm"] == arm and s["fold"] == f), key=lambda s: s["t"]):
                    x = None if s["selected"] is None else ev[(f, f"{arm}|{s['t']}|{s['selected']}")]
                    m = metrics(x["scen"][sc] if x else d0, d0)
                    m["fallback"] = x is None
                    lst.append(m)
                assert len(lst) == 3
                items[arm] = lst
            for name, lst in items.items():
                avg = {k: mean_of(lst, k) for k in lst[0] if k != "fallback"}
                avg["fallback"] = sum(m["fallback"] for m in lst)
                avg["reach"] = bool(avg["clean_nontrust"] <= 0 and avg["clean_rej"] <= 0 and avg["tam_nontrust"] > 0)
                avg["e31_pass"] = bool(avg["clean_nontrust"] <= 0 and avg["tam_nontrust"] > 0)
                per[(sc, held, name)] = avg
                rows.append({"scen": sc, "held": held, "name": name, "mean": avg, "individual": lst})
    compare = {}
    for v in ("main", "sens"):
        for fam in FAMS:
            name = f"{v}|{fam}"
            seeds, tab = {}, collections.Counter()
            for held in files:
                t, r = per[("drift", held, "C-TLp")], per[("drift", held, name)]
                diff = t["tam_nontrust"] - r["tam_nontrust"]
                cat = "both" if t["reach"] and r["reach"] else "only_TLp" if t["reach"] else "only_rule" if r["reach"] else "neither"
                gap = "TLp>+50" if diff > MARGIN else "rule>+50" if diff < -MARGIN else "within50"
                tab[cat] += 1
                seeds[held] = {"category": cat, "gap": gap, "diff_flag": diff,
                               "TLp": {k: t[k] for k in ("clean_nontrust", "clean_rej", "tam_nontrust", "reach", "e31_pass")},
                               "rule": {k: r[k] for k in ("clean_nontrust", "clean_rej", "tam_nontrust", "reach", "e31_pass")}}
            compare[name] = {"table": {k: tab[k] for k in ("only_TLp", "only_rule", "both", "neither")}, "seeds": seeds,
                             "reach_TLp": sum(s["TLp"]["reach"] for s in seeds.values()), "reach_rule": sum(s["rule"]["reach"] for s in seeds.values()),
                             "e31_pass_TLp": sum(s["TLp"]["e31_pass"] for s in seeds.values()), "e31_pass_rule": sum(s["rule"]["e31_pass"] for s in seeds.values())}
    bin_tab = {}
    for name in ["D0"] + [f"main|{f}" for f in FAMS] + ["C-TLp"]:
        by = {}
        for f, held in enumerate(files):
            if name == "C-TLp":
                xs = [ev[(f, f"C-TLp|{s['t']}|{s['selected']}")] if s["selected"] else ev[(f, "D0")]
                      for s in E["e31_selection"] if s["arm"] == name and s["fold"] == f]
            else:
                xs = [ev.get((f, name), ev[(f, "D0")])]
            by[held] = [[x["bins"][i] for x in xs] for i in range(len(BINS))]
        bin_tab[name] = [{"bin": list(b), "n_per_model": sum(by[h][i][0][0] for h in files),
                          "flag_rate": statistics.fmean(statistics.fmean(m[1] / m[0] for m in by[h][i]) for h in files if by[h][i][0][0]),
                          "per_seed": {h: statistics.fmean(m[1] / m[0] for m in by[h][i]) for h in files if by[h][i][0][0]}}
                         for i, b in enumerate(BINS)]
    json.dump({"post_hoc_design": True, "development_data_no_verdict": True, "compare": compare, "bins": bin_tab, "rows": rows},
              open(os.path.join(a.out, "report.json"), "w"), indent=1)
    for name, c in compare.items():
        print(f"{name}: table {c['table']} | reach TLp {c['reach_TLp']} rule {c['reach_rule']} | E31 口徑 TLp {c['e31_pass_TLp']} rule {c['e31_pass_rule']}")
        for held, s in c["seeds"].items():
            t, r = s["TLp"], s["rule"]
            print(f"  {held} {s['category']:9s} {s['gap']:9s} TLp block {t['clean_nontrust']:+8.1f} rej {t['clean_rej']:+7.1f} flag {t['tam_nontrust']:+7.1f}"
                  f" | rule block {r['clean_nontrust']:+8.1f} rej {r['clean_rej']:+7.1f} flag {r['tam_nontrust']:+7.1f}")
    for sc in SCEN:
        for name in ("main|R-down", "main|R-two", "main|R-level", "sens|R-down", "C-TLp"):
            xs = [per[(sc, h, name)] for h in files]
            print(f"[{sc}] {name}: mean block {mean_of(xs, 'clean_nontrust'):+.1f} rej {mean_of(xs, 'clean_rej'):+.1f} flag {mean_of(xs, 'tam_nontrust'):+.1f}"
                  f" abs_tam {mean_of(xs, 'abs_tam_nontrust')} D0 {mean_of(xs, 'abs_tam_nontrust_D0')} regret_post {mean_of(xs, 'post_regret')} D0 {mean_of(xs, 'post_regret_D0')}")
    for name, b in bin_tab.items():
        print("bins", name, [(tuple(x["bin"]), x["n_per_model"], round(x["flag_rate"], 3)) for x in b])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "report"]); ap.add_argument("out")
    ap.add_argument("--e31"); ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args()
    P.DET_KEYS = ("det_R_all", "det_n_all")
    if a.cmd == "run" and (not a.e31 or os.path.exists(a.out)):
        sys.exit("須給 --e31；輸出目錄已存在則停")
    if a.cmd == "report" and os.path.exists(os.path.join(a.out, "report.json")):
        sys.exit("拒絕覆寫 report.json")
    {"run": run, "report": report}[a.cmd](a)


if __name__ == "__main__":
    main()
