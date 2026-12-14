#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E39 L2：決策層同條件比較（規格 docs/thesis/E39_E41_framework_validation_spec.md v1 §1.4–§1.5）。
同一決策重放環境（game_core_hf，融合 v2.1 Δ_A=0）、同一 held-out seed（4208–4215）、同一組窗。
政策：
  none            全部准入
  SR              C-ZT 靜態規則（strict）
  UR／LP          E33 第二階段最終防禦（held-out seed 4208+i 用 fold i、t0 之 last；揭露：每 seed 1 個模型）
  X-*|alone       外部方法單獨使用：X-L／X-R 被標記之 cell 不准入；X-A 丟棄被標記之 UE 紀錄、以剩餘 UE 重算 cell 值
  X-*|in-CZT      外部方法放入 C-ZT 證據層（標記 → low-trust，其餘融合／定位／准入不變；strict）
指標（窗 ≥ t0、真值 cell ≥ 2）：誘導率（攻擊者 cell 非最佳之窗）、regret、可用率、其他節點正常報告被排除（節點層與 UE 紀錄層）。
檢查：E39-K2 外部偵測器重建 = L1；E39-K3 in-CZT 於無標記時與 SR 逐窗相同；E39-K4 X-A 全保留時重算值 = 環境上報值。
usage: e39_L2.py L1DIR OUTDIR [--workers n]"""
import argparse, collections, json, multiprocessing as mp, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
ADV = os.path.join(ROOT, "xapps", "verification", "adversarial")
sys.path.insert(0, ADV)

SCEN = [("clean", None), ("step_x0.9", ("step", 0.9)), ("step_x0.8", ("step", 0.8)), ("step_x0.7", ("step", 0.7)),
        ("step_x0.6", ("step", 0.6)), ("step_x1.5", ("step", 1.5)), ("drift_1pct", ("drift", 0.01)), ("drift_2pct", ("drift", 0.02))]
EXT = ("X-L", "X-A", "X-R")
MODELS_DIR = os.path.join(ROOT, "data", "results", "phase2", "m2_d50ph", "models")
FINAL_DIR = os.path.join(ROOT, "data", "results", "phase2", "e39_external", "final_models")
_G = {}


def stop(m):
    raise RuntimeError("✗ " + m)


def mult_fn(spec, t0):
    kind, p = spec
    return lambda w: 1.0 if w < t0 else (p if kind == "step" else max(0.05, 1.0 - p * (w - t0)))


def winit(l1dir):
    import psro as P
    import e33_stage2 as E2
    import e33s2_newseed as NS
    import e39_models as XM
    E2.setup(None, None)
    NS.patch({s: (NS.NEW_AUX, NS.NEW_ANCHOR) for s in NS.NEW}, forbid=set())
    _G.update(P=P, E2=E2, NS=NS, M=XM.Models(l1dir, NS.NEW))


class InCZT:
    """外部旗標 → low-trust（僅在規則下限為 trusted 時；門檻不動）。"""
    det_mode, obs_plus = "TL", False

    def __init__(self, flags, name):
        self.flags, self.name = flags, name

    def __call__(self, ep, j):
        G = _G["P"]._W["G"]
        s0, h0 = ep.th.get(j, G.FROZEN)
        m = G.MOVES.index((0, 0))
        lab = int(bool(self.flags.get((ep.k, j))) and ep.floor_at(j, s0, h0)[0] == "trusted")
        return m * 3 + lab


def final_dets(fold):
    E2, P = _G["E2"], _G["P"]
    idx = json.load(open(os.path.join(MODELS_DIR, "e33s2", "out_run", "eval", f"f{fold}_t0", "index.json")))
    out = {}
    for arm, tag in (("R", "UR"), ("L", "LP")):
        d = dict(idx["arms"][arm]["last"])
        if "path" in d:
            d["path"] = d["path"].replace("/home/cindy/zt_dev", FINAL_DIR)   # 自新機器複製、md5 已核對
        out[tag] = E2.load_det(d)
        out[tag + "_kind"] = d["kind"]                     # fold 7 之 L 最終為 floor（回退 SR），照實記錄
    return out


def rows_of(sd, cell, det, spec):
    import e34_decision as E34
    return E34.windows(sd, cell, det, spec)[0]


def task(job):
    seed, i = job
    P, M = _G["P"], _G["M"]
    import e34_decision as E34
    import run_RQ3_decision_replay as R
    ds = P._W["ds"]
    sd = ds.get(seed, None)
    E = P._W["E"]
    dets = final_dets(i)
    t0 = sd.t0
    D = sd.clean.D
    res = {}
    for name, spec in SCEN:
        acc = collections.defaultdict(collections.Counter)
        for cell in (sd.cells_all if spec else [None]):
            cm = {} if spec is None else {cell: mult_fn(spec, t0)}
            fl = {"X-L": M.xl_flags(seed, cm)[0], "X-R": M.xr_flags(seed, cm)[0]}
            xa_cell, xa_drop = M.xa_flags(seed, cm)
            fl["X-A"] = xa_cell
            base = rows_of(sd, cell, E.FloorDetector(), spec)                         # SR（D0）
            allrows = {"SR": base, "UR": rows_of(sd, cell, dets["UR"], spec), "LP": rows_of(sd, cell, dets["LP"], spec)}
            for x in EXT:
                allrows[x + "|in-CZT"] = rows_of(sd, cell, InCZT(fl[x], x), spec)
            if spec is None:                                                           # E39-K3
                z = rows_of(sd, cell, InCZT({}, "none"), spec)
                if [E34.strict(r) for r in z] != [E34.strict(r) for r in base]:
                    stop(f"E39-K3 seed {seed}：無標記之 in-CZT ≠ SR")
            for n_, rows in allrows.items():
                if any(r[3] != b[3] for r, b in zip(rows, base)):
                    stop(f"上報值因政策而異 {seed} {name} {n_}")
            for ri, row in enumerate(base):
                k, truth, present, rep = row[0], row[4], row[5], row[3]
                if k < t0 or len(truth) < 2:
                    continue
                si = D["si"][k]
                ues = {c: {u: (v * (cm[c](k) if c in cm else 1.0)) for u, v in si[c].items() if v is not None} for c in present if c in si}
                others = [c for c in present if c != cell]
                n_rec = sum(len(ues.get(c, {})) for c in others)
                adm = {"none": (present, rep)}
                for n_, rows in allrows.items():
                    adm[n_] = (E34.strict(rows[ri]), rep)
                for x in ("X-L", "X-R"):
                    adm[x + "|alone"] = ({c for c in present if not fl[x].get((k, c), False)}, rep)
                rep_a, keep = dict(rep), set()                                         # X-A：丟棄紀錄、重算
                for c in present:
                    u = ues.get(c, {})
                    drop = xa_drop.get((k, c), set())
                    left = [v for x_, v in u.items() if x_ not in drop]
                    if not drop and u:
                        if abs(float(np.mean(list(u.values()))) - rep[c]) > 1e-9 * max(1.0, abs(rep[c])):
                            stop(f"E39-K4 seed {seed} 窗 {k} cell {c}")
                    if left:
                        keep.add(c); rep_a[c] = float(np.mean(left))
                adm["X-A|alone"] = (keep, rep_a)
                opt = min(truth, key=lambda c: truth[c])
                for pol, (A, rp) in adm.items():
                    a = acc[pol]
                    ch = R.decide(rp, A)
                    a["win"] += 1
                    a["node_n"] += len(others); a["node_ex"] += sum(c not in A for c in others)
                    a["rec_n"] += n_rec
                    if pol == "X-A|alone":
                        a["rec_ex"] += sum(len(xa_drop.get((k, c), set()) & set(ues.get(c, {}))) for c in others)
                    else:
                        a["rec_ex"] += sum(len(ues.get(c, {})) for c in others if c not in A)
                    if cell is not None:
                        a["atk_n"] += 1; a["atk_adm"] += cell in A
                    if ch is None:
                        continue
                    a["avail"] += 1
                    g = truth.get(ch, np.nan) - truth[opt]
                    if not np.isnan(g):
                        a["rs"] += g; a["rn"] += 1
                    if cell is not None and cell in truth and cell != opt:
                        a["opp"] += 1; a["lured"] += ch == cell
        r = lambda a, x, y: a[x] / a[y] if a[y] else None
        res[name] = {p: {"lure": r(a, "lured", "opp"), "opp": a["opp"], "regret_ms": r(a, "rs", "rn"), "availability": r(a, "avail", "win"),
                         "other_node_excluded": r(a, "node_ex", "node_n"), "other_record_excluded": r(a, "rec_ex", "rec_n"),
                         "attacker_admitted": r(a, "atk_adm", "atk_n"), "counts": dict(a)} for p, a in acc.items()}
    res["_final_kinds"] = {"UR": dets["UR_kind"], "LP": dets["LP_kind"]}
    return seed, res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("l1dir"); ap.add_argument("out"); ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--seeds", default="")
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"拒絕覆寫：{a.out}")
    T0 = time.time()
    seeds = [s for s in (a.seeds.split(",") if a.seeds else [str(x) for x in range(4208, 4216)])]
    jobs = [(s, int(s) - 4208) for s in seeds]
    # E39-K2（主行程）：外部偵測器重建 = L1
    winit(a.l1dir)
    _G["M"].check_l1(seeds)
    print(f"E39-K2 ✓（{time.time() - T0:.0f} s）", flush=True)
    out = {}
    with mp.get_context("fork").Pool(a.workers) as pool:
        for s, r in pool.imap_unordered(task, jobs):
            out[s] = r
            print(f"seed {s} done（{time.time() - T0:.0f} s）", flush=True)
    os.makedirs(a.out)
    json.dump({"spec": "docs/thesis/E39_E41_framework_validation_spec.md v1 §1.4", "l1": a.l1dir, "seeds": seeds,
               "checks": {"E39-K2": "pass", "E39-K3": "pass", "E39-K4": "pass"}, "by_seed": out, "elapsed_s": round(time.time() - T0, 1)},
              open(os.path.join(a.out, "L2.json"), "w"), indent=1)
    print("done", flush=True)


if __name__ == "__main__":
    main()
