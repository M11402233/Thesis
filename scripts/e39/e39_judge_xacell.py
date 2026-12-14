#!/usr/bin/env python3
"""§1.6／§1.7 對 X-A|alone-cell 之判讀（cwd = e39_external）。"""
import json, math, numpy as np
L2 = json.load(open('L2/L2.json'))['by_seed']; XC = json.load(open('L2_xacell/L2_xacell.json'))['by_seed']
S = sorted(L2); DOWN = ["step_x0.9","step_x0.8","step_x0.7","step_x0.6","drift_1pct","drift_2pct"]
eff = lambda dl, ex: (math.inf if dl > 0 else (0.0 if dl == 0 else -math.inf)) if ex == 0 else dl / ex
m = lambda xs: np.mean(xs)
for sc in DOWN + ["step_x1.5", "clean"]:
    g = lambda pol, k, src=None: [(XC if pol == "X-A|alone-cell" else L2)[s][sc][pol][k] for s in S]
    print(f"{sc:11s} lure: none {m(g('none','lure')) if sc!='clean' else float('nan'):.3f} SR {m(g('SR','lure')) if sc!='clean' else float('nan'):.3f}"
          f" | X-A alone-cell {m(g('X-A|alone-cell','lure')) if sc!='clean' else float('nan'):.3f} (exNode {m(g('X-A|alone-cell','other_node_excluded')):.3f})"
          f" | X-A in-CZT {m(g('X-A|in-CZT','lure')) if sc!='clean' else float('nan'):.3f} (exNode {m(g('X-A|in-CZT','other_node_excluded')):.3f})")
    if sc in DOWN:
        r = {}
        for base in ("SR", "UR"):
            r[f"{base}>XA-cell eff"] = sum(eff(L2[s][sc]['none']['lure'] - L2[s][sc][base]['lure'], L2[s][sc][base]['other_node_excluded'])
                                           > eff(XC[s][sc]['none']['lure'] - XC[s][sc]['X-A|alone-cell']['lure'], XC[s][sc]['X-A|alone-cell']['other_node_excluded']) for s in S)
        r["in-CZT<alone-cell lure"] = sum(L2[s][sc]['X-A|in-CZT']['lure'] < XC[s][sc]['X-A|alone-cell']['lure'] for s in S)
        r["dLure SR>alone-cell"] = sum(L2[s][sc]['none']['lure'] - L2[s][sc]['SR']['lure'] > XC[s][sc]['none']['lure'] - XC[s][sc]['X-A|alone-cell']['lure'] for s in S)
        print("   ", r)
