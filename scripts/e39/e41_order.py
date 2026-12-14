#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E41：部署順序驗證（規格 docs/thesis/E39_E41_framework_validation_spec.md v1 §3），非學習型攻擊部分。
同一決策重放環境（game_core_hf，v2.1 Δ_A=0 之 View，定位函式換成 last-record：simple_locate.ci_scope_last，
事件 w ≤ k；有定位／hold／D2 待定之窗延後一窗發布 = 等一窗），held-out 4208–4215，strict 准入。
組態（累加）：
  S0 none          全部准入
  S1 id+last       只用硬性證據：located／hold／absent／R1_*（C_i、D2）不准入；統計證據（S_i、D1）不用
  S2 +peer         = 靜態規則全部（SR，含 S_i／D1）
  S3 +direction    = UR 起始版（E32 R-down，fold i）
  S4 co-trained    = UR 最終版（E33 第二階段 fold i、t0 之 last）
順序對照 P1：Q1 peer+direction（UR 起始版之統計結果，但不用硬性證據）→ S3。
攻擊：名單（刪 1–4 causal_own、捏造 1）、延遲（×0.8、×0.6、×1.5、漂移 1 %/s）、同節點合併（刪 1 ＋ ×0.6）。
檢查：E41-K1 S2 於乾淨資料與 SR 之 strict 准入逐窗相同（同一環境自洽）；E41-K2 S1 ⊇ S2 准入（S1 只少用證據）。
usage: e41_order.py OUTDIR [--workers n] [--seeds ...]"""
import argparse, collections, json, multiprocessing as mp, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
ADV = os.path.join(ROOT, "xapps", "verification", "adversarial")
sys.path[:0] = [HERE, ADV, os.path.join(ROOT, "xapps", "verification", "residuals")]
E32_SEL = os.path.join(ROOT, "data", "results", "phase2", "e39_external", "e32_copy", "selection.json")
FINAL_DIR = os.path.join(ROOT, "data", "results", "phase2", "e39_external", "final_models")
MODELS_DIR = os.path.join(ROOT, "data", "results", "phase2", "m2_d50ph", "models")
HARD = ("located", "hold_timeout_ci", "hold_timeout_d2", "absent")
_G = {}


def stop(m):
    raise RuntimeError("✗ " + m)


def winit():
    import psro as P
    import e33_stage2 as E2
    import e33s2_newseed as NS
    import ho_fusion_v21 as W
    import simple_locate as SL
    E2.setup(None, None)
    NS.patch({s: (NS.NEW_AUX, NS.NEW_ANCHOR) for s in NS.NEW}, forbid=set())
    W.ci_scope_v21 = SL.ci_scope_last                       # last-record（w ≤ k）；View 之發布規則使其等一窗
    _G.update(P=P, E2=E2)


def attacks():
    G = _G["P"]._W["G"]
    A = [("del1", G.ListScript("del", 1, "causal_own"), None), ("del2", G.ListScript("del", 2, "causal_own"), None),
         ("del4", G.ListScript("del", 4, "causal_own"), None), ("fab1", G.ListScript("fab", 1), None),
         ("step_x0.8", None, ("step", 0.8)), ("step_x0.6", None, ("step", 0.6)), ("step_x1.5", None, ("step", 1.5)),
         ("drift_1pct", None, ("drift", 0.01)), ("del1+x0.6", G.ListScript("del", 1, "causal_own"), ("step", 0.6))]
    return A


def episode(sd, cell, det, script, spec):
    """逐窗：(k, final{j: (dec, rid)}, pub, reported, truth, present, tampered)"""
    G, E = _G["P"]._W["G"], _G["P"]._W["E"]
    atk = None if spec is None else G.ScriptedAttack(*spec)
    ep = E.new_episode(sd, cell) if cell is not None else G.Episode(sd, None)
    ep.det_mode, ep.obs_plus = getattr(det, "det_mode", "F"), getattr(det, "obs_plus", False)
    if script is not None:
        ep.set_script(script)
    rows = []
    while ep.k < sd.n:
        k = ep.k
        ep.begin(multiplier=None if atk is None else atk.multiplier(ep))
        own = {}
        for j in ep.sd.nodes[k]:
            if j in ep.view.ann_nodes[k]:
                own[j] = ep.floor_at(j, *ep.th.get(j, G.FROZEN))[2]["own"]     # 統計證據之自身判定（不含硬性證據）
        G.B.decide_pending(ep, det)
        rep, tam = dict(ep.reported), ep.tampered
        present = {c for c, u in ep.cells.items() if c != G.LTE and u}
        pub = ep.view.pub[k]
        ep.end()
        fin = {j: (d, r) for (kk, j), (d, r, _) in ep.final.items() if kk == k}
        rows.append((k, fin, pub, rep, dict(sd.truth[k]), present, tam, own))
    return rows


def admitted(row, mode):
    k, fin, pub, _, _, present, _, own = row
    # 等一窗之代價另以 late 計（與 E35 之 oth_lost 同口徑：依最後發布之判定計排除，延遲不算排除）
    if mode == "none":
        return set(present)
    out = set()
    for j in present:
        d, r = fin.get(j, ("absent", "absent"))
        hard = r in HARD or str(r).startswith("R1_") or d == "hold"
        if mode == "hard":                                   # S1：只用硬性證據
            ok = not hard
        elif mode == "stat":                                 # Q1：只用統計證據（不用硬性證據）
            # 硬性證據擋下之節點：方向規則未評估（規則只在下限為 trusted 時作用），以其 S_i／D1 自身判定代替（揭露）
            ok = (own.get(j) == "trusted") if hard else d == "trusted"
        else:                                                # strict
            ok = d == "trusted"
        if ok:
            out.add(j)
    return out


def dets_for(fold):
    E2, P = _G["E2"], _G["P"]
    E = P._W["E"]
    import rule_baseline as R
    sel = [s for s in json.load(open(E32_SEL)) if s["fold"] == fold and s["version"] == "main"][0]["families"]["R-down"]
    ur0 = R.RuleDetector("R-down", sel["L"], R.INF if sel["theta"] is None else sel["theta"], sel["target"])
    idx = json.load(open(os.path.join(MODELS_DIR, "e33s2", "out_run", "eval", f"f{fold}_t0", "index.json")))
    urf = E2.load_det(dict(idx["arms"]["R"]["last"]))
    return {"SR": E.FloorDetector(), "UR0": ur0, "URf": urf}


def task(job):
    seed, fold = job
    import run_RQ3_decision_replay as R
    P = _G["P"]
    ds = P._W["ds"]
    sd = ds.get(seed, None)
    t0 = sd.t0
    dets = dets_for(fold)
    res = {}
    # 乾淨：E41-K1（S2 = SR strict 自洽）與 E41-K2
    clean = {n: episode(sd, None, d, None, None) for n, d in dets.items()}
    for row in clean["SR"]:
        a1, a2 = admitted(row, "hard"), admitted(row, "strict")
        if not a2 <= a1:
            stop(f"E41-K2 seed {seed} 窗 {row[0]}")
    cfg = {"S0_none": ("SR", "none"), "S1_id_last": ("SR", "hard"), "S2_peer": ("SR", "strict"),
           "S3_direction": ("UR0", "strict"), "S4_cotrained": ("URf", "strict"), "Q1_peer_dir_only": ("UR0", "stat")}
    for name, script, spec in [("clean", None, None)] + attacks():
        acc = collections.defaultdict(collections.Counter)
        for cell in (sd.cells_all if (script or spec) else [None]):
            rows = clean if cell is None else {n: episode(sd, cell, d, script, spec) for n, d in dets.items()}
            base = rows["SR"]
            for i, row in enumerate(base):
                k, truth, present, rep = row[0], row[4], row[5], row[3]
                if k < t0 or len(truth) < 2:
                    continue
                opt = min(truth, key=lambda c: truth[c])
                others = [c for c in present if c != cell]
                for cn, (dn, mode) in cfg.items():
                    r_ = rows[dn][i]
                    if r_[3] != rep:
                        stop(f"上報值因偵測端而異 {seed} {name} {k} {dn}")
                    A = admitted(r_, mode)
                    a = acc[cn]
                    a["win"] += 1
                    a["late"] += mode != "none" and r_[2] > k
                    a["node_n"] += len(others); a["node_ex"] += sum(c not in A for c in others)
                    if cell is not None:
                        a["atk_n"] += 1; a["atk_adm"] += cell in A
                        a["tam_n"] += bool(r_[6]); a["tam_adm"] += bool(r_[6]) and cell in A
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
        res[name] = {c: {"lure": r(a, "lured", "opp"), "regret_ms": r(a, "rs", "rn"), "availability": r(a, "avail", "win"), "late_share": r(a, "late", "win"),
                         "other_node_excluded": r(a, "node_ex", "node_n"), "attacker_admitted": r(a, "atk_adm", "atk_n"),
                         "tampered_admitted": r(a, "tam_adm", "tam_n"), "counts": dict(a)} for c, a in acc.items()}
    return seed, res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--workers", type=int, default=3); ap.add_argument("--seeds", default="")
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"拒絕覆寫：{a.out}")
    T0 = time.time()
    seeds = a.seeds.split(",") if a.seeds else [str(x) for x in range(4208, 4216)]
    winit()
    out = {}
    with mp.get_context("fork").Pool(a.workers) as pool:
        for s, r in pool.imap_unordered(task, [(s, int(s) - 4208) for s in seeds]):
            out[s] = r
            print(f"seed {s} done（{time.time() - T0:.0f} s）", flush=True)
    os.makedirs(a.out)
    json.dump({"spec": "docs/thesis/E39_E41_framework_validation_spec.md v1 §3", "seeds": seeds, "locate": "last-record (simple_locate.ci_scope_last), wait one window",
               "checks": {"E41-K2": "pass"}, "by_seed": out, "elapsed_s": round(time.time() - T0, 1)}, open(os.path.join(a.out, "E41.json"), "w"), indent=1)
    print("done", flush=True)


if __name__ == "__main__":
    main()
