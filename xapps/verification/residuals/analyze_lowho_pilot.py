#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""analyze_lowho_pilot.py — D-50PH 低換手試跑之換手統計（docs/thesis/D50PH_lowHO_pilot_spec.md §2–§3）。只讀換手事件與連線名單。
usage: analyze_lowho_pilot.py PILOT_DIR OUT.json [--ref D50PH_aux_dir]
--ref：同 seed 之 D-50PH 300 秒 run；僅作對照（相同時段），不用於選值。"""
import argparse, bisect, collections, filecmp, json, os, statistics, sys
import ho_fusion as H

NS, UES, T0, T1 = H.NS, 50, 1.0, 31.0


def metrics(d):
    starts = [(int(round(float(p[0]) * NS)), int(p[1]), int(p[3]), int(p[4])) for p in H._rows(os.path.join(d, "EnbHandoverStartStats.txt"))]
    ends = [(int(round(float(p[0]) * NS)), int(p[1]), int(p[3])) for p in H._rows(os.path.join(d, "EnbHandoverEndStats.txt"))]
    lim = int(T1 * NS)
    ho, _ = H.pair_events([x for x in starts if x[0] < lim], [x for x in ends if x[0] < lim])
    ev = [e for e in ho if e[0] >= T0 * NS]
    by = collections.defaultdict(list)
    for t, i, s, g in ev:
        by[i].append((t / NS, s, g))
    gaps = [b[0] - a[0] for v in by.values() for a, b in zip(v, v[1:])]
    back = sum(any(0 < u - t <= 5 and h == s for u, _, h in v) for v in by.values() for t, s, g in v)
    rows = collections.defaultdict(list)
    for p in H._rows(os.path.join(d, "R9_enb_uemap.txt")):
        t = int(p[0])
        if T0 * NS <= t < lim and int(p[1]) in H.MMW:
            rows[t].append((int(p[1]), int(p[3]), int(p[4])))
    T = sorted(rows)
    serv = [H.serving_window(rows[t])[0] for t in T]
    pairs = [(a[i], b[i]) for a, b in zip(serv, serv[1:]) for i in a if a[i] is not None and b.get(i) is not None]
    have = sum(v is not None for s in serv for v in s.values())
    return {"n_ho": len(ev), "R": len(ev) / (UES * (T1 - T0)), "median_gap_s": statistics.median(gaps) if gaps else None,
            "return_5s_share": back / len(ev) if ev else None, "adjacent_change_share": sum(a != b for a, b in pairs) / len(pairs),
            "adjacent_pairs": len(pairs), "no_mmw_serving_share": 1 - have / (UES * len(T)), "windows": len(T),
            "first_T_s": T[0] / NS, "last_T_s": T[-1] / NS}, ho


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pilot"); ap.add_argument("out"); ap.add_argument("--ref")
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit("拒絕覆寫 " + a.out)
    summ = open(os.path.join(a.pilot, "summary.txt")).read()
    res, ev = {}, {}
    for v in ("base", "6", "10", "15"):
        if f"{v} rc=0 " not in summ:
            sys.exit(f"✗ {v} 未正常結束")
        res[v], ev[v] = metrics(os.path.join(a.pilot, v))
    if len({r["windows"] for r in res.values()}) != 1 or res["base"]["windows"] != 30:
        sys.exit(f"✗ 名單缺窗 { {v: r['windows'] for v, r in res.items()} }")
    for v in ("6", "10", "15"):
        r = res[v]
        r["events_differ_from_base"] = not all(filecmp.cmp(os.path.join(a.pilot, "base", f), os.path.join(a.pilot, v, f), shallow=False)
                                               for f in ("EnbHandoverStartStats.txt", "EnbHandoverEndStats.txt"))
        r["R_over_base"] = r["R"] / res["base"]["R"]
        r["meets_target"] = r["R"] <= res["base"]["R"] / 5
    effective = all(res[v]["events_differ_from_base"] for v in ("6", "10", "15")) and res["15"]["R"] < res["base"]["R"]
    chosen = next((v for v in ("6", "10", "15") if effective and res[v]["meets_target"]), None)
    out = {"runs": res, "parameter_effective": effective, "target_R": res["base"]["R"] / 5, "chosen_HoSinrDifference": chosen}
    if a.ref:
        m, ho = metrics(a.ref)
        out["ref_same_period"] = m
        out["ref_events_equal_base"] = ho == ev["base"]
    json.dump(out, open(a.out, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
