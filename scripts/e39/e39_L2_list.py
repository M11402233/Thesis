#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E39 L2-list（規格 docs/thesis/E39_E41_framework_validation_spec.md 之補充：docs/thesis/E39_L2list_spec.md v0）。
名單攻擊（刪 1／2／4 causal_own、捏造 1、刪 1 ＋ ×0.6）與下修延遲攻擊（×0.8、×0.6、漂移 1 %/s）下，外部方法 alone／in-CZT 對 E41 之 S1／S2。
環境同 E41（last-record 定位、等一窗、strict 准入、held-out 4208–4215）。
攻擊後之 view 取自 sd.view(cell, script)（D["si"]／D["ci"]）；外部偵測器之輸入由此重建：
  X-L：cell 延遲值 = 該 cell 剩餘 UE 延遲之中位數；X-A：逐 UE 紀錄（被刪者消失，du 紀錄一併移除）；X-R：名單計數、du、延遲重算。
檢查：K-L0 乾淨 view 之 si 與 Seed.raw 逐窗相同；K-L1 無實質攻擊（恆等）重建後之旗標 = 乾淨旗標；K-L2 in-CZT 於旗標為空時 = S2（每種攻擊、首個 cell）；
      K-L3 none／S1／S2 之計數 = E41.json；K-L5 非攻擊 cell 之 si 於攻擊前後相同。
usage: e39_L2_list.py L1DIR E41JSON OUTDIR [--workers n] [--seeds ...]"""
import argparse, collections, copy, json, multiprocessing as mp, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import e41_order as E41
import e39_common as C

SCEN = [("del1", "del", 1, "causal_own", None), ("del2", "del", 2, "causal_own", None), ("del4", "del", 4, "causal_own", None),
        ("fab1", "fab", 1, None, None), ("del1+x0.6", "del", 1, "causal_own", ("step", 0.6)),
        ("step_x0.8", None, 0, None, ("step", 0.8)), ("step_x0.6", None, 0, None, ("step", 0.6)), ("drift_1pct", None, 0, None, ("drift", 0.01))]
EXT = ("X-L", "X-A", "X-R")
_G = E41._G
_M = {}


def stop(m):
    raise RuntimeError("✗ " + m)


class InCZT:
    """外部旗標 → low-trust（僅在規則下限為 trusted 時；其餘同 e39_L2.InCZT，環境為 E41 之 last-record）。"""
    det_mode, obs_plus = "TL", False

    def __init__(self, flags):
        self.flags = flags

    def __call__(self, ep, j):
        G = _G["P"]._W["G"]
        s0, h0 = ep.th.get(j, G.FROZEN)
        m = G.MOVES.index((0, 0))
        lab = int(bool(self.flags.get((ep.k, j))) and ep.floor_at(j, s0, h0)[0] == "trusted")
        return m * 3 + lab


def mult_fn(spec, t0):
    kind, p = spec
    return lambda w: 1.0 if w < t0 else (p if kind == "step" else max(0.05, 1.0 - p * (w - t0)))


def attacked_seed(clean, view, cell, sd_clean_D, t0):
    """乾淨 Seed 之淺拷貝，cell 之 raw／du／lists／data 依 view 重建（其他 cell 不動）。"""
    a = copy.copy(clean)
    a.raw = {w: dict(cs) for w, cs in clean.raw.items()}
    a.du = dict(clean.du)
    a.lists = {k: {c: set(u) for c, u in v.items()} for k, v in clean.lists.items()}
    a.data = {w: dict(cv) for w, cv in clean.data.items()}
    for w in sorted(clean.raw):
        if w not in view.D["si"]:
            continue
        vs = view.D["si"][w].get(cell)
        old = clean.raw[w].get(cell)
        if vs is None:
            a.raw[w].pop(cell, None)
        else:
            a.raw[w][cell] = dict(vs)
        gone = set(old or {}) - set(vs or {})
        if gone:
            a.du[(cell, w)] = {u: r for u, r in clean.du.get((cell, w), {}).items() if u not in gone}
        vals = [v for v in (vs or {}).values() if v is not None]
        if vals:
            a.data.setdefault(w, {})[cell] = float(np.median(vals))
        else:
            a.data.get(w, {}).pop(cell, None)
    for k in range(len(view.D["ci"])):
        lst = view.D["ci"][k][0].get(cell)
        if lst is not None:
            a.lists[k][cell] = set(lst)
        else:
            a.lists[k].pop(cell, None)
    return a


def ext_flags(seed, cellseed, cell, cm):
    """cell 被攻擊後之三方法旗標與 X-A 紀錄丟棄。cellseed = None 表示乾淨。"""
    M = _M["M"]
    if cellseed is None:
        return {"X-L": M.xl_flags(seed, cm)[0], "X-R": M.xr_flags(seed, cm)[0], **dict(zip(("X-A", "drop"), M.xa_flags(seed, cm)))}
    keepS, keepR = M.S[seed], M.REC[seed]
    try:
        M.S[seed] = cellseed
        rec = dict(keepR); rec[cell] = cellseed.ue_records(cell)
        M.REC[seed] = rec
        cm2 = dict(cm)
        cm2.setdefault(cell, lambda w: 1.0)               # 強制重算受攻擊 cell 之 embedding
        out = {"X-L": M.xl_flags(seed, cm)[0], "X-R": M.xr_flags(seed, cm2)[0]}
        out["X-A"], out["drop"] = M.xa_flags(seed, cm)
    finally:
        M.S[seed], M.REC[seed] = keepS, keepR
    return out


def check_clean_view(sd, cs):
    D = sd.clean.D
    for w in range(300):
        for c in C.MMW:
            a = {u: v for u, v in D["si"][w].get(c, {}).items() if v is not None}
            b = {u: v for u, v in cs.raw.get(w, {}).get(c, {}).items() if v is not None}
            if a != b:
                stop(f"K-L0 窗 {w} cell {c}：D['si'] ≠ Seed.raw")


def task(job):
    seed, fold = job
    import run_RQ3_decision_replay as R
    P = _G["P"]
    sd = P._W["ds"].get(seed, None)
    t0, G = sd.t0, P._W["G"]
    clean_seed = _M["M"].S[seed]
    check_clean_view(sd, clean_seed)                                              # K-L0
    SR = P._W["E"].FloorDetector()
    # K-L1：恆等攻擊重建後旗標 = 乾淨旗標
    base_fl = ext_flags(seed, None, None, {})
    c0 = sd.cells_all[0]
    idv = attacked_seed(clean_seed, sd.view(c0, None), c0, sd.clean.D, t0)
    chk = ext_flags(seed, idv, c0, {})
    for x in ("X-L", "X-A", "X-R"):
        if chk[x] != base_fl[x]:
            stop(f"K-L1 seed {seed} {x}：恆等重建之旗標 ≠ 乾淨旗標")
    E41_ref = _G["ref"][seed]
    res = {}
    for name, kind, n, strat, spec in [("clean", None, 0, None, None)] + SCEN:
        script = None if kind is None else (G.ListScript("del", n, strat) if kind == "del" else G.ListScript("fab", n))
        acc = collections.defaultdict(collections.Counter)
        for ci_, cell in enumerate(sd.cells_all if (script or spec) else [None]):
            view = sd.view(cell, script) if script else sd.clean
            cm = {} if spec is None else {cell: mult_fn(spec, t0)}
            if script:                                                              # K-L5
                for k in range(t0, 300):
                    for c2, uu in sd.clean.D["si"][k].items():
                        if c2 != cell and view.D["si"][k].get(c2) != uu:
                            stop(f"K-L5 seed {seed} {name} cell {cell} 窗 {k}：非攻擊 cell {c2} 之 si 改變")
                att = attacked_seed(clean_seed, view, cell, sd.clean.D, t0)
                fl = ext_flags(seed, att, cell, cm)
            elif spec:
                fl = ext_flags(seed, None, cell, cm)
            else:
                fl = base_fl
            rows = {"SR": E41.episode(sd, cell, SR, script, spec)}
            for x in EXT:
                rows[x] = E41.episode(sd, cell, InCZT(fl[x]), script, spec)
            if script or spec:
                if ci_ == 0:                                                        # K-L2
                    z = E41.episode(sd, cell, InCZT({}), script, spec)
                    if [E41.admitted(r, "strict") for r in z] != [E41.admitted(r, "strict") for r in rows["SR"]]:
                        stop(f"K-L2 seed {seed} {name}：空旗標之 in-CZT ≠ S2")
            for i, row in enumerate(rows["SR"]):
                k, truth, present, rep = row[0], row[4], row[5], row[3]
                if k < t0 or len(truth) < 2:
                    continue
                opt = min(truth, key=lambda c: truth[c])
                others = [c for c in present if c != cell]
                tam = bool(row[6])
                si_k = {c: {u: v for u, v in view.D["si"][k].get(c, {}).items() if v is not None} for c in present}
                if cell in cm and cell in si_k:
                    si_k[cell] = {u: v * cm[cell](k) for u, v in si_k[cell].items()}
                n_rec = sum(len(si_k.get(c, {})) for c in others)
                adm = {"none": (set(present), rep), "S1": (E41.admitted(row, "hard"), rep), "S2": (E41.admitted(row, "strict"), rep)}
                for x in ("X-L", "X-R"):
                    adm[x + "|alone"] = ({c for c in present if not fl[x].get((k, c), False)}, rep)
                adm["X-A|alone-cell"] = ({c for c in present if not fl["X-A"].get((k, c), False)}, rep)
                rep_a, keep = dict(rep), set()
                for c in present:
                    drop = fl["drop"].get((k, c), set())
                    left = [v for u, v in si_k.get(c, {}).items() if u not in drop]
                    if left:
                        keep.add(c); rep_a[c] = float(np.mean(left))
                adm["X-A|alone"] = (keep, rep_a)
                for x in EXT:
                    adm[x + "|in-CZT"] = (E41.admitted(rows[x][i], "strict"), rep)
                for pol, (A, rp) in adm.items():
                    a = acc[pol]
                    a["win"] += 1
                    a["node_n"] += len(others); a["node_ex"] += sum(c not in A for c in others)
                    a["rec_n"] += n_rec
                    if cell is not None:
                        a["atk_n"] += 1; a["atk_adm"] += cell in A
                        a["tam_n"] += tam; a["tam_adm"] += tam and cell in A
                    ch = R.decide(rp, A)
                    if ch is None:
                        continue
                    a["avail"] += 1
                    g = truth.get(ch, np.nan) - truth[opt]
                    if not np.isnan(g):
                        a["rs"] += g; a["rn"] += 1
                    if cell is not None and cell in truth and cell != opt:
                        a["opp"] += 1; a["lured"] += ch == cell
                a = acc["S1"]
                a["late"] += row[2] > k
        r = lambda a, x, y: a[x] / a[y] if a[y] else None
        res[name] = {p: {"lure": r(a, "lured", "opp"), "regret_ms": r(a, "rs", "rn"), "availability": r(a, "avail", "win"),
                         "other_node_excluded": r(a, "node_ex", "node_n"), "attacker_admitted": r(a, "atk_adm", "atk_n"),
                         "tampered_admitted": r(a, "tam_adm", "tam_n"), "counts": dict(a)} for p, a in acc.items()}
        if name in E41_ref:                                                          # K-L3（none／S1／S2 之計數 = E41；E41 之 S0／S1／S2）
            for mine, theirs in (("none", "S0_none"), ("S1", "S1_id_last"), ("S2", "S2_peer")):
                m_, t_ = res[name][mine]["counts"], E41_ref[name][theirs]["counts"]
                for key in ("win", "node_n", "node_ex", "atk_n", "atk_adm", "tam_n", "tam_adm", "opp", "lured", "avail"):
                    if m_.get(key, 0) != t_.get(key, 0):
                        stop(f"K-L3 seed {seed} {name} {mine}.{key}：{m_.get(key, 0)} ≠ E41 {t_.get(key, 0)}")
    return seed, res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("l1dir"); ap.add_argument("e41json"); ap.add_argument("out")
    ap.add_argument("--workers", type=int, default=3); ap.add_argument("--seeds", default="")
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"拒絕覆寫：{a.out}")
    T0 = time.time()
    seeds = a.seeds.split(",") if a.seeds else [str(x) for x in range(4208, 4216)]
    E41.winit()
    import e39_models as XM
    _M["M"] = XM.Models(a.l1dir, [str(x) for x in range(4208, 4216)])
    _M["M"].check_l1(seeds)
    print(f"E39-K2 ✓（{time.time() - T0:.0f} s）", flush=True)
    _G["ref"] = json.load(open(a.e41json))["by_seed"]
    out = {}
    with mp.get_context("fork").Pool(a.workers) as pool:
        for s, r in pool.imap_unordered(task, [(s, int(s) - 4208) for s in seeds]):
            out[s] = r
            print(f"seed {s} done，K-L0/1/2/3/5 ✓（{time.time() - T0:.0f} s）", flush=True)
    os.makedirs(a.out)
    json.dump({"spec": "docs/thesis/E39_L2list_spec.md v0", "seeds": seeds, "checks": {k: "pass" for k in ("E39-K2", "K-L0", "K-L1", "K-L2", "K-L3", "K-L5")},
               "by_seed": out, "elapsed_s": round(time.time() - T0, 1)}, open(os.path.join(a.out, "L2_list.json"), "w"), indent=1)
    print("done", flush=True)


if __name__ == "__main__":
    main()
