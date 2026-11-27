#!/usr/bin/env python3
"""diag_v2_assumptions.py — 防禦規格 v2 §9 之假設驗證（乾淨 D-50PH，唯讀）。usage: ROOT SEEDS OUT.json"""
import os, sys, json, collections
import ho_fusion as H

N = 300
res = {}
for s in sys.argv[2].split(","):
    D = H.load_seed(os.path.join(sys.argv[1], f"D50PH_ues50_t300_seed{s}_aux"))
    serv, events = D["serv"], D["events"]
    ev = collections.defaultdict(list)
    for t, i, a, b, w in sorted(events):
        ev[i].append((w, a, b))
    c = collections.Counter(); lag = collections.Counter()
    # V-A1／A2：serving 改變 vs 事件對齊窗
    for i in ev.keys() | {i for k in serv for i in serv[k]}:
        for k in range(1, N):
            A, B = serv[k - 1].get(i), serv[k].get(i)
            if A is None or B is None or A == B:
                continue
            c["changes"] += 1
            ws = [w for w, a, b in ev[i] if b == B and abs(w - k) <= 3]
            d = min((w - k for w in ws), key=abs) if ws else None
            lag["none" if d is None else str(d)] += 1
    # V-B1–B3：可信歸屬
    for i in {i for k in serv for i in serv[k]}:
        E = ev.get(i, [])
        if not E:
            c["never_ho_ues"] += 1
        for k in range(N):
            if serv[k].get(i) is None:
                continue
            c["ue_windows"] += 1
            if any(w in (k, k + 1) for w, _, _ in E):
                c["undef_in_ho"] += 1; continue
            past = [(w, b) for w, a, b in E if w <= k - 1]
            if not past:
                c["undef_no_event"] += 1; continue
            e = past[-1][1]
            c["defined"] += 1; c["agree"] += e == serv[k][i]
            if e != serv[k][i] and c["disagree_examples"] < 3:
                c["disagree_examples"] += 1; res.setdefault("examples", []).append(dict(seed=s, imsi=i, k=k, e=e, s=serv[k][i]))
    res[s] = dict(c, lag=dict(lag), coverage=round(c["defined"] / c["ue_windows"], 4), agreement=round(c["agree"] / max(c["defined"], 1), 6))
    print(s, json.dumps(res[s]), flush=True)
json.dump(res, open(sys.argv[3], "w"), indent=1)
