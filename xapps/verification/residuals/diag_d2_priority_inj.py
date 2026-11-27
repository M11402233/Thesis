#!/usr/bin/env python3
"""diag_d2_priority_inj.py — 同 run_D2_injection 之主設定注入（目標 (A%7)+2），比較 P-now 與 P-short 之偵測是否不同（唯讀診斷）。"""
import os, sys, json, collections
import ho_fusion as H
from diag_d2_priority import run, N
root, out = sys.argv[1], sys.argv[3]
res = {}
for s in sys.argv[2].split(","):
    D = H.load_seed(os.path.join(root, f"D50PH_ues50_t300_seed{s}_aux")); serv = D["serv"]
    ue_ev = collections.defaultdict(list)
    for e in D["events"]: ue_ev[e[1]].append(e)
    c = collections.Counter(); ex = []
    for i in sorted({i for k in serv for i in serv[k]}):
        base = {kk: ({i: serv[kk][i]} if i in serv[kk] else {}) for kk in range(N)}
        for k in range(1, N - 1):
            A = serv[k - 1].get(i)
            if A is None or serv[k].get(i) != A or serv[k + 1].get(i) != A: continue
            s2 = dict(base); s2[k] = {i: (A % 7) + 2}
            a, _ = run(s2, ue_ev[i], "now"); b, _ = run(s2, ue_ev[i], "short")
            da = a[k][0] == "violated" or a[k + 1][0] == "violated"; db = b[k][0] == "violated" or b[k + 1][0] == "violated"
            oth = sum(1 for kk in a if kk not in (k, k + 1) and a[kk][0] != b[kk][0])
            c["n"] += 1; c["det_now"] += da; c["det_short"] += db; c["differ"] += da != db; c["other_window_differ"] += oth
            if da != db and len(ex) < 3: ex.append(dict(imsi=i, k=k, now=da, short=db))
    res[s] = dict(c, examples=ex); print(s, dict(c), flush=True)
json.dump(res, open(out, "w"), indent=1)
