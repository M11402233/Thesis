import json, math, numpy as np
L2 = json.load(open('L2/L2.json'))['by_seed']
seeds = sorted(L2)
DOWN = ["step_x0.9","step_x0.8","step_x0.7","step_x0.6","drift_1pct","drift_2pct"]
def eff(dl, ex):
    if ex == 0: return math.inf if dl > 0 else (0.0 if dl == 0 else -math.inf)
    return dl/ex
print("final kinds", {s: L2[s]['_final_kinds'] for s in seeds})
out = {}
for sc in DOWN + ["step_x1.5","clean"]:
    print(f"\n== {sc}")
    pols = [p for p in L2[seeds[0]][sc]]
    for p in pols:
        v = [L2[s][sc][p] for s in seeds]
        g = lambda k: [x[k] for x in v]
        lure = g('lure'); ex = g('other_node_excluded'); exr = g('other_record_excluded'); reg = g('regret_ms')
        fm = lambda a: '  -  ' if a[0] is None else f"{np.mean(a):.3f} [{min(a):.3f},{max(a):.3f}]"
        print(f"  {p:12s} lure {fm(lure)}  exNode {fm(ex)}  exRec {fm(exr)}  regret {fm(reg)}")
    if sc in DOWN:
        res = {}
        for base in ("SR","UR"):
            for x in ("X-L","X-A","X-R"):
                cnt = 0; cnt_dl = 0
                for s in seeds:
                    d = L2[s][sc]; n = d['none']['lure']
                    eb = eff(n - d[base]['lure'], d[base]['other_node_excluded'])
                    ex_ = eff(n - d[x+'|alone']['lure'], d[x+'|alone']['other_node_excluded'])
                    cnt += eb > ex_
                    cnt_dl += (n - d[base]['lure']) > (n - d[x+'|alone']['lure'])
                res[f"{base}>{x}|alone eff"] = cnt; res[f"{base}>{x}|alone dlure"] = cnt_dl
        for x in ("X-L","X-A","X-R"):
            res[f"{x} in<alone excl"] = sum(L2[s][sc][x+'|in-CZT']['other_node_excluded'] < L2[s][sc][x+'|alone']['other_node_excluded'] for s in seeds)
        out[sc] = res
        print("  judge:", res)
for x in ("X-L","X-A","X-R"):
    print(x, "clean in<alone excl", sum(L2[s]['clean'][x+'|in-CZT']['other_node_excluded'] < L2[s]['clean'][x+'|alone']['other_node_excluded'] for s in seeds))
json.dump(out, open('judge_L2.json','w'), indent=1)

# §1.7 Q2（事後修訂）：in-CZT 誘導率 < alone 誘導率，≥ 6/8；並列排除率
print("\n== §1.7 Q2 by lure (post-hoc): #seeds in-CZT lure < alone lure; mean exclusion in / alone")
for sc in DOWN:
    print(sc, {x: (sum(L2[s][sc][x+'|in-CZT']['lure'] < L2[s][sc][x+'|alone']['lure'] for s in seeds),
                   round(float(np.mean([L2[s][sc][x+'|in-CZT']['other_node_excluded'] for s in seeds])), 3),
                   round(float(np.mean([L2[s][sc][x+'|alone']['other_node_excluded'] for s in seeds])), 3)) for x in ("X-L","X-A","X-R")})
