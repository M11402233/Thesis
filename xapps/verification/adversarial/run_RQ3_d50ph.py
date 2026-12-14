#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_RQ3_d50ph.py — RQ3 於 D-50PH、融合 v2.1（規則版 D0、Δ_A = 0），併報融合 v1（docs/thesis/RQ3_D50PH_spec.md v3）。
v3（§11）：逐節點 P_j(k) 決定當秒可否使用（same_second，主）；deferred = 允許延後決策的可用性，併報等待；delay 指令核對延後範圍。
v2（§9）：U 由 RxPacketTrace 排程符號計算（主）；原生 du-cell PRB 併報（*_native）並附涵蓋率；R-2 改 R-2a／R-2b。
導向與准入沿用 run_RQ3_decision_replay 之 decide／admitted；資料、尺度、基線、初始歸屬取自 game_core_hf.SeedData（LOSO）。
usage（ZT_DATASET=d50ph ZT_DELAY_SOURCE=percell_uemed ZT_FUSION_ORDER=severity ZT_HF_FUSION=v21-dA0 ZT_HF_ANCHOR=…）:
  run_RQ3_d50ph.py check --ref ref_round0.json [--workers n]     R-1～R-6；只印通過與否，不寫結果
  run_RQ3_d50ph.py delay OUT.json --ref …                        §11.2 延後範圍核對（乾淨資料）
  run_RQ3_d50ph.py run OUT --ref ref_round0.json [--workers n]   正式結果"""
import argparse, collections, json, multiprocessing as mp, os, statistics, sys

import numpy as np
import game_core_hf as G
import ho_fusion as H
import ho_fusion_v21 as W
import zt_kpm_xapp as X
import prb_reader as PRB
import run_RQ3_decision_replay as R
import datasets as DS

N, T0 = G.N, G.N // 2
VERSIONS = ("v21", "v1")
BOOKS = ("same_second", "deferred")                          # 當秒決策（主）、允許延後決策的可用性
POLICIES = R.CONSUMERS
ATTACKS = R.ATTACKS
CELLS = tuple(sorted(H.MMW))
_DS = None


def stop(msg):
    raise G.SpecStop("✗ " + msg)


def aux_dir(seed):
    return os.path.dirname(DS.aux_path(seed, "x"))


# ---------------------------------------------------------------- PRB（全 cell 共用時間軸；缺報不補值）
def load_prb(aux):
    """{(cell, k): U 之分子 PRB}, 缺報清單。k 依全部 cell 報表時間之聯集排序（個別 cell 缺某秒時不位移）。"""
    rows, stamps = {}, set()
    for c in CELLS:
        import csv
        with PRB._open(os.path.join(aux, f"du-cell-{c}.txt")) as fh:
            rows[c] = list(csv.DictReader(fh))
        stamps |= {r["timestamp"] for r in rows[c]}
    order = sorted(stamps, key=int)
    if len(order) < N:
        stop(f"PRB {aux}: 報表時點 {len(order)} < {N}")
    steps = np.diff(np.array([int(t) for t in order[:N]]))
    if steps.min() < 900 or steps.max() > 1100:              # 時間欄為 ms；相鄰報表應約 1 s
        stop(f"PRB {aux}: 報表間隔異常 {steps.min()}–{steps.max()} ms")
    idx = {t: k for k, t in enumerate(order)}
    out = collections.defaultdict(float)
    for c in CELLS:
        for r in rows[c]:
            k = idx[r["timestamp"]]
            if k < N:
                out[(c, k)] += float(r["RRU.PrbUsedDl.UEID"])
    missing = [(c, k) for c in CELLS for k in range(N) if (c, k) not in out]
    return dict(out), missing


def cross_check_prb(seed):
    """§9：U_PHY（全部 (cell, 窗)）、U_native（只含有報表者）、R-2a／R-2b 與涵蓋率"""
    aux = aux_dir(seed)
    prb, missing = load_prb(aux)
    sym = PRB.symbols_from_phy(aux, N)
    full = PRB.SLOTS_PER_S * PRB.SYMS_PER_SLOT
    keys = [(c, k) for c in CELLS for k in range(N)]
    U = {key: sym.get(key, 0.0) / full for key in keys}
    Un = {k: v / PRB.PRB_CONST for k, v in prb.items()}
    out_of_range = [key for key in keys if not 0.0 <= U[key] <= 1.0]                      # R-2a
    d = {key: v - U[key] * PRB.PRB_CONST for key, v in prb.items()}
    above = sorted((key for key, x in d.items() if x > PRB.TOL), key=lambda key: -d[key])  # R-2b

    def cover(k0):
        den = sum(U[key] for key in Un if key[1] >= k0)
        return sum(v for key, v in Un.items() if key[1] >= k0) / den if den else None
    return dict(n=len(d), phy_rows=sum(sym.get(key, 0) > 0 for key in keys), max_U_phy=max(U.values()),
                R2a_out_of_range=len(out_of_range), R2b_native_above_phy=len(above),
                R2b_examples=[(key, prb[key], U[key] * PRB.PRB_CONST) for key in above[:5]], max_native_minus_phy=max(d.values()),
                over_tol_abs=sum(abs(x) > PRB.TOL for x in d.values()), missing=missing,
                missing_with_symbols=[m for m in missing if sym.get(m, 0)],
                coverage_all=cover(0), coverage_eval=cover(T0),
                R2_pass=not (out_of_range or above) and any(sym.get(key, 0) > 0 for key in keys), U=U, U_native=Un)


# ---------------------------------------------------------------- 判定 → 准入輸入
def verdicts(sd, D, version):
    """{k: {node: ann}}。ann 欄位：decision／action／admitted／evidence_gate／pub（P_j(k)）／flagged（本身 located 或 hold）"""
    out = collections.defaultdict(dict)
    if version == "v21":
        for a in W.run_seed_v21(D, sd.scale, sd.base, sd.init):
            d = "rejected" if a["why"] == "located" else ("hold" if a["held"] else a["own_decision"])
            gate = a["node"] not in D["si"][a["window"]] or X.verify_si(D["si"][a["window"]], a["node"], sd.scale)[0] == "unavailable"
            out[a["window"]][a["node"]] = dict(decision=d, evidence_gate=gate, pub=a["published_at_window"],
                                               flagged=bool(a["held"] or a["why"] == "located"))
    else:
        for a in H.run_seed(D, sd.scale, sd.base)[0]:
            out[a["window"]][a["node"]] = dict(decision=a["decision"], evidence_gate=a["evidence_gate"],
                                               pub=a["published_at_window"], flagged=False)
    for k, anns in out.items():
        for a in anns.values():
            a["action"] = X.ACTION.get(a["decision"])        # hold 無動作
            a["admitted"] = a["decision"] == "trusted" and not a["evidence_gate"]
            if a["pub"] < k or (version == "v21" and a["pub"] > k + 1):          # R-5
                stop(f"R-5 窗 {k} P_j(k) = {a['pub']}（{version}）")
    return out


def wait_of(anns, k):
    """等待版：該窗全部註記發布所需之秒數"""
    return max((a["pub"] - k for a in anns.values()), default=0)


def admit(policy, anns, present, k=None):
    """准入節點集合（只取有上報者）。k 非 None（當秒版）時，P_j(k) > k 之節點不可用（C_none 不依賴驗證）；hold 任何政策皆不准入。"""
    usable = {j: a for j, a in anns.items() if a["decision"] != "hold" and (k is None or a["pub"] <= k)}
    return R.admitted(policy, usable, present) & present


# ---------------------------------------------------------------- 一個序列
def new_acc():
    return collections.defaultdict(float)


def replay(sd, D_true, D_rep, anns_by, atk_cell, U, Un, acc):
    """D_true：乾淨資料（真值）；D_rep：回報（受攻擊）；vv = verdicts(...)；就地累加 acc[(book, policy)]"""
    for k in range(T0, N):
        truth = sd.truth[k]
        if len(truth) < 2:
            continue
        opt = min(truth, key=lambda c: truth[c])
        cells = D_rep["si"][k]
        present = {c for c, u in cells.items() if c != G.LTE and u}
        rep = {c: G._mean(v) for c, v in cells.items() if c != G.LTE and G._vals(v)}
        anns = anns_by.get(k, {})
        wait = wait_of(anns, k)
        for book in BOOKS:
            for pol in POLICIES:
                a = acc[(book, pol)]
                adm = admit(pol, anns, present, k if book == "same_second" else None)
                w = wait if book == "deferred" and pol != "C_none" else 0
                a["win"] += 1
                a["late_win"] += wait > 0
                a["wait_sum"] += w; a["wait_win"] += w > 0; a["wait_max"] = max(a["wait_max"], w)
                a["cap_base"] += len(present); a["cap_kept"] += len(adm)      # 各 cell 容量相同
                for j in present:
                    if (j, k) in U:
                        a["prb_base"] += U[(j, k)]; a["one_base"] += 1
                        if j in adm:
                            a["prb_kept"] += U[(j, k)]; a["one_kept"] += 1
                    else:
                        a["prb_missing"] += 1
                    if (j, k) in Un:                          # 原生（併報）
                        a["prbn_base"] += Un[(j, k)]
                        if j in adm:
                            a["prbn_kept"] += Un[(j, k)]
                    else:
                        a["native_missing"] += 1
                a["opt_excluded"] += opt not in adm
                ch = R.decide(rep, adm)
                if ch is None:
                    continue
                a["avail"] += 1
                a["avail_after_wait"] += w > 0
                g = truth.get(ch, np.nan) - truth[opt]
                if not np.isnan(g):
                    a["regret_sum"] += g; a["regret_n"] += 1
                a["wrong"] += ch != opt
                if atk_cell is not None and atk_cell in truth and atk_cell != opt:
                    a["lure_opp"] += 1; a["lured"] += ch == atk_cell
        for j, x in anns.items():                             # 只因時間而損失者
            acc["late_nodes"]["n"] += x["pub"] > k
            acc["late_nodes"]["admissible"] += x["pub"] > k and x["admitted"]


def metrics(a):
    r = lambda x, y: a[x] / a[y] if a[y] else None
    return {"rho_cap": r("cap_kept", "cap_base"),
            "sched_share_admitted": r("prb_kept", "prb_base"), "v_prb": None if not a["prb_base"] else 1 - a["prb_kept"] / a["prb_base"],
            "sched_admitted_prb28": a["prb_kept"] * PRB.N_RB_CFG1 / a["win"] if a["win"] else None,
            "sched_present_prb28": a["prb_base"] * PRB.N_RB_CFG1 / a["win"] if a["win"] else None,
            "availability": r("avail", "win"), "opt_excluded": r("opt_excluded", "win"), "regret_ms": r("regret_sum", "regret_n"),
            "wrong": r("wrong", "avail"), "lured": r("lured", "lure_opp"), "windows": a["win"], "decided": a["avail"],
            "late_windows": a["late_win"], "mean_wait_s": r("wait_sum", "win"), "waited_windows": a["wait_win"],
            "waited_share": r("wait_win", "win"), "max_wait_s": a["wait_max"], "decided_after_wait": a["avail_after_wait"],
            "prb_missing": a["prb_missing"], "u1_rho": r("one_kept", "one_base"),
            "native_share_admitted": r("prbn_kept", "prbn_base"), "native_missing": a["native_missing"]}


def seed_task(job):
    seed, U, Un = job
    sd = _DS.get(seed)
    D = sd.clean.D
    res = {}
    for version in VERSIONS:
        for name, kind, param in ATTACKS:
            acc = collections.defaultdict(new_acc)
            for cell in (sd.cells_all if kind else [None]):
                if kind:
                    D2 = dict(D)
                    w = R.apply_attack([(k, D["si"][k]) for k in range(N)], cell, kind, param, T0)
                    D2["si"] = {k: c for k, (_, c) in enumerate(w)}
                else:
                    D2 = D
                replay(sd, D, D2, verdicts(sd, D2, version), cell, U, Un, acc)
            res[f"{version}|{name}"] = {**{f"{b}|{p}": metrics(acc[(b, p)]) for b in BOOKS for p in POLICIES},
                                        "late_nodes": dict(acc["late_nodes"])}
    return seed, res


def init_worker():
    global _DS
    _DS = G.DataStore()


# ---------------------------------------------------------------- 檢查
def clean_counts(sd, anns):
    """同 ref_round0.count 之乾淨判定計數（固定評估集合、缺列 = absent、全部窗）"""
    c = collections.Counter()
    for k in range(N):
        for j in sd.nodes[k]:
            a = anns.get(k, {}).get(j)
            c[f"dc_clean_{a['decision'] if a else 'absent'}"] += 1
            c["clean_n"] += 1
    return c


def check_task(job):
    seed, ref = job
    sd = _DS.get(seed)
    D = sd.clean.D
    prb = cross_check_prb(seed)
    U, Un = prb.pop("U"), prb.pop("U_native")               # R-2 不通過：其餘檢查照跑，最後整體停止
    vv = verdicts(sd, D, "v21")                               # R-5 在內
    got = clean_counts(sd, vv)                             # R-1
    exp = {k: v for k, v in ref.items() if k.startswith("dc_clean_") or k == "clean_n"}
    if {k: v for k, v in got.items() if v} != {k: v for k, v in exp.items() if v}:
        stop(f"R-1 seed {seed}: {dict(got)} != {exp}")
    verdicts(sd, D, "v1")
    runs = []
    for _ in range(2):                                        # R-4
        acc = collections.defaultdict(new_acc)
        replay(sd, D, D, verdicts(sd, D, "v21"), None, U, Un, acc)
        runs.append({k: dict(v) for k, v in acc.items()})
    if runs[0] != runs[1]:
        stop(f"R-4 seed {seed}: 兩次重放不同")
    for k in range(T0, N):
        present = {c for c, u in D["si"][k].items() if c != G.LTE and u}
        anns = vv.get(k, {})
        if admit("C_none", anns, present, k) != present or admit("C_none", anns, present) != present:
            stop(f"R-4 seed {seed} 窗 {k}: C_none ≠ 有上報節點")
        late = {j for j, a in anns.items() if a["pub"] > k}
        for p in POLICIES[1:]:                                # R-6
            now, wt = admit(p, anns, present, k), admit(p, anns, present)
            if (not late and now != wt) or now & late or now != wt - late:
                stop(f"R-6 seed {seed} 窗 {k} {p}")
    acc = collections.defaultdict(new_acc)                    # R-3：U ≡ 1
    one = {(c, k): 1.0 for c in CELLS for k in range(N)}
    replay(sd, D, D, vv, None, one, one, acc)
    for key, a in acc.items():
        if key != "late_nodes":
            m = metrics(a)
            if m["rho_cap"] is None or abs(m["rho_cap"] - m["sched_share_admitted"]) > 1e-12 or abs(m["rho_cap"] - m["native_share_admitted"]) > 1e-12:
                stop(f"R-3 seed {seed} {key}")
    return seed, prb, sum(wait_of(vv.get(k, {}), k) > 0 for k in range(N))


def delay_task(seed):
    """§11.2：乾淨資料之延後窗，逐窗列節點數"""
    sd = _DS.get(seed)
    D = sd.clean.D
    d2 = H.d2_eval(D["serv"], D["events"], N)
    res = {}
    for version in VERSIONS:
        vv = verdicts(sd, D, version)
        rows = []
        for k in range(N):
            anns = vv.get(k, {})
            late = [j for j, a in anns.items() if a["pub"] > k]
            if not late:
                continue
            present = {c for c, u in D["si"][k].items() if c != G.LTE and u}
            rows.append(dict(window=k, nodes=len(anns), late_nodes=len(late), whole_window=len(late) == len(anns),
                             present_nodes=len(present), late_present=len(present & set(late)),
                             present_without_annotation=len(present - set(anns)),
                             late_flagged=sum(anns[j]["flagged"] for j in late),
                             late_only_with_window=sum(not anns[j]["flagged"] for j in late),
                             d2_pending=bool(d2[k]["pending"]), late_admissible=sum(anns[j]["admitted"] for j in late),
                             waits=sorted({anns[j]["pub"] - k for j in late})))
        res[version] = rows
    return seed, res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "delay", "run"]); ap.add_argument("out", nargs="?")
    ap.add_argument("--ref", required=True); ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    if os.environ.get("ZT_HF_FUSION") != "v21-dA0":
        sys.exit("須 ZT_HF_FUSION=v21-dA0")
    if a.cmd != "check" and (not a.out or os.path.exists(a.out)):
        sys.exit("delay／run 須給不存在之輸出")
    ref = json.load(open(a.ref))
    if ref["fusion"] != "v21-dA0":
        sys.exit("ref 之融合版本不符")
    seeds = G.seed_files()
    with mp.Pool(a.workers, initializer=init_worker) as pool:
        checks = pool.map(check_task, [(s, ref["by_seed"][s]["clean"]) for s in seeds], chunksize=1)
        for seed, prb, late in checks:
            print(f"seed {seed}: R-1、R-3–R-6 通過；R-2 {'通過' if prb['R2_pass'] else '✗ 不通過'}（超出 [0,1] {prb['R2a_out_of_range']}、原生高於實體層 {prb['R2b_native_above_phy']}；原生−實體層最大 {prb['max_native_minus_phy']:.3f} PRB）；"
                  f"最大 U {prb['max_U_phy']:.3f}；涵蓋率 全序列 {prb['coverage_all']:.3f}／評估區間 {prb['coverage_eval']:.3f}；原生比對 {prb['n']} 筆、|差|>0.5 {prb['over_tol_abs']}、缺報 {len(prb['missing'])}"
                  f"{' ' + str(prb['R2b_examples'][:3]) if prb['R2b_examples'] else ''}", flush=True)
        if not all(p["R2_pass"] for _, p, _ in checks):
            sys.exit("✗ R-2 不通過：停止，不寫任何結果")
        print("ALL CHECKS PASSED", flush=True)
        if a.cmd == "check":
            return
        if a.cmd == "delay":
            res = dict(pool.map(delay_task, seeds, chunksize=1))
            summ = {}
            for v in VERSIONS:
                for span, k0 in (("all", 0), ("eval", T0)):
                    rows = [r for s in seeds for r in res[s][v] if r["window"] >= k0]
                    tot = {key: sum(r[key] for r in rows) for key in ("nodes", "late_nodes", "present_nodes", "late_present",
                           "present_without_annotation", "late_flagged", "late_only_with_window", "late_admissible", "d2_pending", "whole_window")}
                    summ[f"{v}|{span}"] = dict(late_windows=len(rows), total_windows=len(seeds) * (N - k0), **tot,
                                               waits=sorted({w for r in rows for w in r["waits"]}),
                                               late_nodes_per_window=dict(sorted(collections.Counter(r["late_nodes"] for r in rows).items())),
                                               by_seed={s: sum(r["window"] >= k0 for r in res[s][v]) for s in seeds})
            json.dump({"spec": "RQ3_D50PH_spec.md v3 §11.2", "clean": True, "summary": summ, "by_seed": res}, open(a.out, "w"), indent=1)
            print(json.dumps(summ, indent=1))
            return
        jobs = []
        for s in seeds:
            c = cross_check_prb(s)
            jobs.append((s, c["U"], c["U_native"]))
        res = dict(pool.map(seed_task, jobs, chunksize=1))
    os.makedirs(a.out)
    agg = {}
    for key in res[seeds[0]]:
        agg[key] = {}
        for col in res[seeds[0]][key]:
            if col == "late_nodes":
                continue
            agg[key][col] = {}
            for m in res[seeds[0]][key][col]:
                v = [res[s][key][col][m] for s in seeds if res[s][key][col][m] is not None]
                agg[key][col][m] = {"median": statistics.median(v), "min": min(v), "max": max(v), "n": len(v)} if v else None
    json.dump({"development_seeds": seeds, "offline_replay": True, "spec": "RQ3_D50PH_spec.md v3", "prb_source": "RxPacketTrace (primary); native du-cell reported as *_native", "by_seed": res, "agg": agg,
               "prb_checks": {s: p for s, p, _ in checks}}, open(os.path.join(a.out, "RQ3_d50ph.json"), "w"), indent=1)
    print("寫入", a.out)


if __name__ == "__main__":
    main()
