#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_DS12_checks.py — D-S12 轉移測試之載入與檢查（docs/thesis/DS12_transfer_spec.md v1）。不含任何轉移分析（等模型定案）。
  export OUT.json                        （ZT_DATASET=d50ph）匯出零調整之估計量：每個 fold（排除同號 seed）之 S_i 尺度與 D1 基線
  check  EST.json PREFIX_DIR OUT.json    （ZT_DATASET=ds12）T-2、T-3、T-4、H-init 旁證與資料性質（不含偵測指標；唯 T-4 之 C_i 乾淨反例數照報）"""
import collections, hashlib, json, os, sys

import numpy as np
import datasets as DS
import ho_fusion as H
import ho_fusion_v21 as W
import zt_kpm_xapp as X

SEEDS = [str(s) for s in range(4200, 4208)]
N = 300


def stop(msg):
    raise SystemExit("✗ " + msg)


def load(seed):
    return H.load_seed(os.path.dirname(DS.aux_path(seed, "x")))


def estimators(raw, exclude):
    """與 game_core_hf.SeedData 同一算式（逐行相同之尺度與基線）"""
    train = [t for t in SEEDS if t not in exclude]
    vals = np.array([v for t in train for k in raw[t]["si"] for c, u in raw[t]["si"][k].items()
                     if c in H.MMW for v in u.values() if v is not None])
    scale = 1.4826 * (float(np.median(np.abs(vals - np.median(vals)))) + 1e-9)
    dw = collections.defaultdict(list)
    for t in train:
        for i, v in H.dwell_from(raw[t]).items():
            dw[i] += v
    return scale, H.d1_baseline(dw)


def ser(base):
    return {str(i): [float(a), float(b)] for i, (a, b) in sorted(base.items())}


def export(out):
    if DS.NAME != "d50ph":
        stop("export 須 ZT_DATASET=d50ph")
    if os.path.exists(out):
        stop(f"拒絕覆寫 {out}")
    raw = {s: load(s) for s in SEEDS}
    res = {}
    for s in SEEDS:
        scale, base = estimators(raw, {s})
        res[s] = {"scale": scale, "base": ser(base)}
    # 與賽局核心同值（同一行程、同一資料）
    import game_core_hf as G
    ds = G.DataStore()
    for s in SEEDS:
        sd = ds.get(s)
        if sd.scale != res[s]["scale"] or ser(sd.base) != res[s]["base"]:
            stop(f"export：fold {s} 與 game_core_hf.SeedData 不同")
    json.dump({"source": "d50ph", "per_fold_excluding": res}, open(out, "w"))
    print("export ok（8 fold，與 game_core_hf.SeedData 逐值相同）", out)


def check(est_path, prefix, out):
    if DS.NAME != "ds12" or DS.N_KNOWN != 12 or X.DS.N_KNOWN != 12:
        stop("check 須 ZT_DATASET=ds12（N_known = 12）")
    if os.path.exists(out):
        stop(f"拒絕覆寫 {out}")
    est = json.load(open(est_path))
    if est["source"] != "d50ph":
        stop("估計量來源非 d50ph")
    raw = {s: load(s) for s in SEEDS}
    res = {"T2": {}, "T3": {}, "T4": {}, "Hinit": {}, "profile": {}}
    for s in SEEDS:
        D = raw[s]
        # T-3 場景事實
        ids = set()
        for k in range(N):
            mm, anc = D["ci"][k]
            ids |= set(anc) | {i for v in mm.values() for i in v} | set(D["serv"][k])
        if ids - set(range(1, 13)):
            stop(f"T-3 seed {s}: IMSI 超出 1–12 {sorted(ids - set(range(1, 13)))}")
        res["T3"][s] = sorted(ids)
        # 錨點
        path = os.path.join(prefix, f"seed{s}_on", "R12_anchor_events.txt")
        anc = W.parse_anchor(path)
        init, st = W.init_timeline(anc, D["T"], {k: D["ci"][k][1] for k in range(N)}, 0)
        # T-2 零調整估計量（逐值取自匯出檔；基線含 IMSI > 12 者保留但不會被查到）
        e = est["per_fold_excluding"][s]
        base_z = {int(i): tuple(v) for i, v in e["base"].items()}
        base_r_scale, base_r = estimators(raw, {s})
        res["T2"][s] = {"scale_zero": e["scale"], "scale_recal": base_r_scale, "baseline_ues_zero": len(base_z),
                        "baseline_ues_recal": len(base_r), "ds12_ues_without_zero_baseline": sorted(set(range(1, 13)) - set(base_z)),
                        "sha256_zero": hashlib.sha256(json.dumps(e, sort_keys=True).encode()).hexdigest()[:16]}
        if ser(base_z) != e["base"]:
            stop(f"T-2 seed {s}: 讀回之基線與匯出檔不同")
        # T-4 零注入重放兩次
        for name, scale, base in (("zero", e["scale"], base_z), ("recal", base_r_scale, base_r)):
            a = W.run_seed_v21(D, scale, base, init)
            b = W.run_seed_v21(load(s), scale, base, init)
            if a != b:
                stop(f"T-4 seed {s} {name}: 兩次重放不同")
        viol = sum(X.verify_ci_ref(D["ci"][k][0], D["ci"][k][1], 0, "set")[0] != "conserved" for k in range(N))
        res["T4"][s] = {"replay_identical": True, "Ci_clean_counterexample_windows": viol}
        # H-init：UE 端 3 s 後切回 LTE（旁證；出現即停）
        sw = []
        for x in H._rows(os.path.join(os.path.dirname(DS.aux_path(s, "x")), "MmWaveSwitchStats.txt")):
            if x[0] == "SwitchToLte" and float(x[1]) >= 3.0:
                sw.append((float(x[1]), x[2]))
        ev = W.V.index_events(D["events"])
        used = {"k<3": 0, "k>=3": 0}
        for k in range(N):
            for i, row in init.items():
                if row[k] is not None and not any(w <= k - 1 for w, *_ in ev.get(i, [])):   # 無過去事件 → attribute_v21 會用初始歸屬（若該 UE 被少報）
                    used["k<3" if k < 3 else "k>=3"] += 1
        first = {i: min((w for w, *_ in ev.get(i, [])), default=None) for i in range(1, 13)}
        res["Hinit"][s] = {"switch_to_lte_after_3s": sw, "init_established": st.get("established", 0), "n_init": len(init),
                           "ue_windows_init_applicable": used, "ue_window_total": N * 12, "first_handover_window": first,
                           "timeline_stats": st}
        # 資料性質（不含偵測指標）
        ues = collections.Counter(); peers = collections.Counter(); node_win = si_un = 0
        for k in range(N):
            cells = D["si"][k]
            valid = {c: [v for v in u.values() if v is not None] for c, u in cells.items() if c in H.MMW}
            have = [c for c, v in valid.items() if v]
            peers[len(have)] += 1
            members = {c for c in D["serv"][k].values() if c is not None}
            for c in members | set(have):
                node_win += 1
                ues[len(valid.get(c, []))] += 1
                si_un += (c not in cells) or X.verify_si(cells, c, e["scale"])[0] == "unavailable"
        res["profile"][s] = {"node_windows": node_win, "valid_ues_per_node_window": dict(sorted(ues.items())),
                             "cells_with_value_per_window": dict(sorted(peers.items())), "Si_unavailable_node_windows": si_un,
                             "handovers": D["n_ho"], "ho_per_ue_per_s": D["n_ho"] / (12 * N)}
    bad = {s: r["switch_to_lte_after_3s"] for s, r in res["Hinit"].items() if r["switch_to_lte_after_3s"]}
    json.dump(res, open(out, "w"), indent=1)
    if bad:
        stop(f"H-init 旁證：3 s 後出現 SwitchToLte，停止回報 {bad}")
    print("T-2、T-3、T-4、H-init 旁證通過；寫入", out)


if __name__ == "__main__":
    {"export": export, "check": check}[sys.argv[1]](*sys.argv[2:])
