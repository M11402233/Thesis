#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E42：拿掉 LTE 錨點之驗證器（規格 docs/thesis/E42_anchor_free_spec.md v0）。
環境同E41（e41_order：last-record、等一窗、held-out 4208–4215、SR 偵測端）；變體 A（錨點）／C1（登記＋連線狀態 P）／C2（只查未登記）。
只讀資料；輸出至新目錄（存在即拒絕）。
usage: e42_anchor_free.py E41JSON OUTDIR [--workers n] [--seeds ...]"""
import argparse, collections, json, multiprocessing as mp, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import e41_order as E41

_G = E41._G
KEYS = ("win", "node_n", "node_ex", "atk_n", "atk_adm", "tam_n", "tam_adm", "opp", "lured", "avail")
CFG = {"S0_none": "none", "S1_id_last": "hard", "S2_peer": "strict"}


def stop(m):
    raise RuntimeError("✗ " + m)


def registered():
    G = _G["P"]._W["G"]
    return frozenset(range(1, G.DS.N_KNOWN + 1))


# ---------------------------------------------------------------- 變體
def ci_scope_c2(mm_lists, anchor, ev, k, init):
    """C2：只查未登記 UE（U − P），列名者定位；不查少報；anchor 參數（此處為 U(t)）不用。"""
    P = _G["REG"]
    union = set().union(*mm_lists.values()) if mm_lists else set()
    located, d = set(), collections.Counter()
    for i in union - P:
        located |= {c for c, s in mm_lists.items() if i in s}; d["unregistered"] += 1
    return located, set(), d


def set_variant(v):
    """於 fork 前設定；回傳還原函式。"""
    G = _G["P"]._W["G"]
    W = G.W
    P = _G["REG"]
    saved = (G.View.__init__, W.ci_scope_v21, W.init_timeline)
    if v == "A":
        return lambda: None
    view0, scope0, init0 = saved

    def view_init(self, D, base, init, name):
        ci0 = D["ci"]
        snap = {k: (ci0[k][0], ci0[k][1]) for k in ci0}
        if v == "C1":
            ci = {k: (ci0[k][0], set(P)) for k in ci0}
        else:
            ci = {k: (ci0[k][0], set().union(*ci0[k][0].values()) if ci0[k][0] else set()) for k in ci0}
        D2 = dict(D); D2["ci"] = ci
        view0(self, D2, base, init, name)
        if D["ci"] is not ci0 or any(D["ci"][k][1] is not snap[k][1] or D["ci"][k][0] is not snap[k][0] for k in ci0):
            stop("E42-K3：包裝改動了呼叫者之 D")

    def init_c1(anchor, T, anchor_lists, dA=0, n_win=E41_N()):
        return init0(anchor, T, {k: set(P) for k in anchor_lists}, dA, n_win)

    G.View.__init__ = view_init
    if v == "C1":
        W.init_timeline = init_c1
    else:
        W.ci_scope_v21 = ci_scope_c2

    def restore():
        G.View.__init__, W.ci_scope_v21, W.init_timeline = saved
    return restore


def E41_N():
    return _G["P"]._W["G"].N


# ---------------------------------------------------------------- 每 seed
def task(job):
    seed, variant = job
    import run_RQ3_decision_replay as R
    P = _G["P"]
    sd = P._W["ds"].get(seed, None)
    t0 = sd.t0
    SR = P._W["E"].FloorDetector()
    res = {}
    clean = E41.episode(sd, None, SR, None, None)
    for name, script, spec in [("clean", None, None)] + E41.attacks():
        acc = collections.defaultdict(collections.Counter)
        for cell in (sd.cells_all if (script or spec) else [None]):
            rows = clean if cell is None else E41.episode(sd, cell, SR, script, spec)
            for row in rows:
                k, truth, present, rep = row[0], row[4], row[5], row[3]
                if not E41.admitted(row, "strict") <= E41.admitted(row, "hard"):
                    stop(f"E42-K2 {variant} seed {seed} {name} 窗 {k}")
                if k < t0 or len(truth) < 2:
                    continue
                opt = min(truth, key=lambda c: truth[c])
                others = [c for c in present if c != cell]
                for cn, mode in CFG.items():
                    A = E41.admitted(row, mode)
                    a = acc[cn]
                    a["win"] += 1
                    a["late"] += mode != "none" and row[2] > k
                    a["node_n"] += len(others); a["node_ex"] += sum(c not in A for c in others)
                    if cell is not None:
                        a["atk_n"] += 1; a["atk_adm"] += cell in A
                        a["tam_n"] += bool(row[6]); a["tam_adm"] += bool(row[6]) and cell in A
                    ch = R.decide(rep, A)
                    if ch is None:
                        continue
                    a["avail"] += 1
                    g = truth.get(ch, np.nan) - truth[opt]
                    if not np.isnan(g):
                        a["rs"] += g; a["rn"] += 1
                    if cell is not None and cell in truth and cell != opt:
                        a["opp"] += 1; a["lured"] += ch == cell
        r = lambda a, x, y: a[x] / a[y] if a[y] else None
        res[name] = {c: {"lure": r(a, "lured", "opp"), "regret_ms": r(a, "rs", "rn"), "availability": r(a, "avail", "win"),
                         "late_share": r(a, "late", "win"), "other_node_excluded": r(a, "node_ex", "node_n"),
                         "attacker_admitted": r(a, "atk_adm", "atk_n"), "tampered_admitted": r(a, "tam_adm", "tam_n"),
                         "counts": dict(a)} for c, a in acc.items()}
    return seed, variant, res


# ---------------------------------------------------------------- K0
def k0_inputs(lines):
    G = _G["P"]._W["G"]
    import ho_fusion as H
    root = os.path.abspath(os.path.join(HERE, "..", ".."))
    sets = [("dev", [str(s) for s in range(4200, 4208)], None, 50),
            ("held-out", [str(s) for s in range(4208, 4216)], None, 50),
            ("D-S12", [str(s) for s in range(4200, 4208)], os.path.join(root, "data", "ues12_ph_r11_seeds", "DS12_ues12_t300_seed{}_aux"), 12)]
    out = {}
    for tag, seeds, fmt, n in sets:
        P = frozenset(range(1, n + 1))
        for s in seeds:
            if fmt is None:
                D = G.raw_seed(s)
            else:
                path = fmt.format(s)
                if not os.path.isdir(path):
                    lines.append(f"{tag} {s}: 目錄不存在 {path}，略過"); continue
                D = H.load_seed(path)
            nw = len(D["ci"])
            eq_anc = sum(D["ci"][k][1] == P for k in D["ci"])
            eq_uni = sum((set().union(*D["ci"][k][0].values()) if D["ci"][k][0] else set()) == P for k in D["ci"])
            sizes = collections.Counter(len(D["ci"][k][1]) for k in D["ci"])
            out[f"{tag}:{s}"] = dict(windows=nw, anchor_eq_P=eq_anc, union_eq_P=eq_uni, anchor_sizes=dict(sizes))
            lines.append(f"{tag} {s}: 窗 {nw}，錨點 == P {eq_anc}，聯集 == P {eq_uni}，錨點大小 {dict(sizes)}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("e41json"); ap.add_argument("out")
    ap.add_argument("--workers", type=int, default=3); ap.add_argument("--seeds", default="")
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"拒絕覆寫：{a.out}")
    T0 = time.time()
    seeds = a.seeds.split(",") if a.seeds else [str(x) for x in range(4208, 4216)]
    E41.winit()
    _G["REG"] = registered()
    ref = json.load(open(a.e41json))["by_seed"]
    k0_lines = []
    k0 = k0_inputs(k0_lines)
    print("\n".join(k0_lines), flush=True)
    out = {s: {} for s in seeds}
    for v in ("A", "C1", "C2"):
        _G["P"]._W["ds"]._c.clear()
        restore = set_variant(v)
        try:
            with mp.get_context("fork").Pool(a.workers) as pool:
                for s, vv, r in pool.imap_unordered(task, [(s, v) for s in seeds]):
                    out[s][vv] = r
                    if vv == "A":                                            # E42-K1
                        for name in r:
                            for mine in CFG:
                                m_, t_ = r[name][mine]["counts"], ref[s][name][mine]["counts"]
                                for key in KEYS:
                                    if m_.get(key, 0) != t_.get(key, 0):
                                        stop(f"E42-K1 seed {s} {name} {mine}.{key}：{m_.get(key, 0)} ≠ E41 {t_.get(key, 0)}")
                    print(f"{vv} seed {s} done（{time.time() - T0:.0f} s）", flush=True)
        finally:
            restore()
    os.makedirs(a.out)
    open(os.path.join(a.out, "K0_inputs.txt"), "w").write("\n".join(k0_lines) + "\n")
    json.dump({"spec": "docs/thesis/E42_anchor_free_spec.md v0", "seeds": seeds, "variants": ["A", "C1", "C2"],
               "registered_n": len(_G["REG"]), "k0": k0,
               "checks": {"E42-K1": "pass", "E42-K2": "pass", "E42-K3": "pass"},
               "by_seed": out, "elapsed_s": round(time.time() - T0, 1)}, open(os.path.join(a.out, "E42.json"), "w"), indent=1)
    print("done", flush=True)


if __name__ == "__main__":
    main()
