#!/usr/bin/env python3
"""E41 判讀（規格 §3.3；cwd = e39_external）。"""
import json, numpy as np, math
d = json.load(open('E41/E41.json'))['by_seed']
S = sorted(d); A = [a for a in d[S[0]] if a != 'clean']
CF = ['S0_none','S1_id_last','S2_peer','S3_direction','S4_cotrained']
def prim(v, a): return v['tampered_admitted'] if a in ('del1','del2','del4','fab1') else v['lure']
print("attacks", A)
print("== mean over seeds: primary metric (del*/fab = tampered admitted; others = lure); clean exNode; late")
for c in CF + ['Q1_peer_dir_only']:
    row = [np.mean([prim(d[s][a][c], a) for s in S]) for a in A]
    print(f"{c:17s}", " ".join(f"{x:.3f}" for x in row), "| clean ex", f"{np.mean([d[s]['clean'][c]['other_node_excluded'] for s in S]):.3f}", "late", f"{np.mean([d[s]['clean'][c]['late_share'] for s in S]):.3f}")
print("\n(i) per stage, per attack: #seeds primary improved-or-equal (tol 1e-9)")
for i in range(1, len(CF)):
    print(f"{CF[i-1]}->{CF[i]}", {a: sum(prim(d[s][a][CF[i]], a) <= prim(d[s][a][CF[i-1]], a) + 1e-9 for s in S) for a in A})
print("\n(ii) protection gain / exclusion gain per stage, per seed")
eff = {}
for i in range(1, len(CF)):
    e = []
    for s in S:
        pg = np.mean([prim(d[s][a][CF[i-1]], a) - prim(d[s][a][CF[i]], a) for a in A])
        xg = d[s]['clean'][CF[i]]['other_node_excluded'] - d[s]['clean'][CF[i-1]]['other_node_excluded']
        e.append(math.inf if (xg == 0 and pg > 0) else (0.0 if xg == 0 and pg == 0 else (-math.inf if xg == 0 else pg / xg)))
    eff[CF[i]] = e
    print(CF[i], ["%.3g" % x for x in e])
print("S1 strictly highest:", sum(all(eff['S1_id_last'][j] > eff[c][j] for c in CF[2:]) for j in range(len(S))), "/8;",
      "highest incl. ties:", sum(all(eff['S1_id_last'][j] >= eff[c][j] for c in CF[2:]) for j in range(len(S))), "/8")
print("\n(iii) S1 vs Q1 clean exclusion: S1<=Q1", sum(d[s]['clean']['S1_id_last']['other_node_excluded'] <= d[s]['clean']['Q1_peer_dir_only']['other_node_excluded'] for s in S), "/8")

# §3.4（事後修訂）：分類後排序
print("\n== §3.4 (post-hoc) classify then rank")
def cls(pg, xg):
    if pg < 0: return (0, 0.0)                 # 反效果
    if pg == 0: return (1, 0.0)                # 無效
    if xg > 0: return (2, pg / xg)             # 取捨：比值
    return (3, pg)                             # 支配：保護增量
names = {0: "反效果", 1: "無效", 2: "取捨", 3: "支配"}
win = 0
for j, s in enumerate(S):
    r = {}
    for i in range(1, len(CF)):
        pg = np.mean([prim(d[s][a][CF[i-1]], a) - prim(d[s][a][CF[i]], a) for a in A])
        xg = d[s]['clean'][CF[i]]['other_node_excluded'] - d[s]['clean'][CF[i-1]]['other_node_excluded']
        r[CF[i]] = cls(pg, xg)
    best = r['S1_id_last']; ok = all(best > r[c] for c in CF[2:])
    win += ok
    print(s, {c[:2]: f"{names[v[0]]}{v[1]:.3g}" for c, v in r.items()}, "S1最高" if ok else "否")
print("S1 highest under §3.4:", win, "/8")
