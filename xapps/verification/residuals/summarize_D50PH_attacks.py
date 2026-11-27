#!/usr/bin/env python3
"""summarize_D50PH_attacks.py — attacks.json → (seed, cell) 等權平均與 seed 間範圍（規格 v1 §5）。只讀。"""
import sys, json, collections
import numpy as np

R = json.load(open(sys.argv[1]))["results"]
rows = collections.defaultdict(lambda: collections.defaultdict(list))
for s, cs in R.items():
    for j, out in cs.items():
        for k, v in out.items():
            if not isinstance(v, dict):
                continue
            for m in ("ci_rate", "ci_rate_set", "ci_rate_card", "delay_violation", "delay_rejected", "n_attackable", "n_no_target", "dual_excluded"):
                if v.get(m) is not None:
                    rows[k][m].append((s, v[m]))
            f = v.get("fusion")
            if f and f["n"]:
                for m in ("not_trusted", "rejected", "clean_not_trusted", "other_nodes_changed"):
                    rows[k]["fus_" + m].append((s, f[m]))
            e = v.get("evidence")
            if e:
                for ref in ("spatial_common", "temporal_common", "spatial_own"):
                    if e.get(ref):
                        rows[k][ref + "_lift"].append((s, e[ref]["lift"])); rows[k][ref + "_onset"].append((s, e[ref]["onset"]))
                        rows[k][ref + "_clean"].append((s, e[ref]["clean"]))
            for m in ("escaped", "trials", "pulses", "violated", "rejected"):
                if m in v and not isinstance(v[m], dict):
                    rows[k]["sum_" + m].append((s, v[m]))
            if k.startswith("E5_"):
                rows[k]["sum_det"].append((s, v["all"]["det"])); rows[k]["sum_n"].append((s, v["all"]["n"]))


def agg(lst, m):
    if m.startswith("sum_"):
        return sum(x for _, x in lst)
    vals = [x for _, x in lst]
    by = collections.defaultdict(list)
    for s, x in lst:
        by[s].append(x)
    sm = [np.mean(v) for v in by.values()]
    return dict(mean=round(float(np.mean(vals)), 4), n=len(vals), seed_min=round(float(min(sm)), 4), seed_max=round(float(max(sm)), 4))


out = {k: {m: agg(l, m) for m, l in ms.items()} for k, ms in rows.items()}
json.dump(out, open(sys.argv[2], "w"), indent=1, ensure_ascii=False)
for k, ms in out.items():
    print(k, {m: (v["mean"] if isinstance(v, dict) else v) for m, v in ms.items()})
