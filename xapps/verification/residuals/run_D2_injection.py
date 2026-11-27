#!/usr/bin/env python3
"""run_D2_injection.py — D2 注入瞬移（D-50PH，ho_fusion 規格 v1 之 D2；設計於看過乾淨結果後寫定，須揭露）。
注入：UE x 於 k−1、k、k+1 之 serving 皆為 A（且 k ≥ 1、k+1 ≤ 299）→ 只把 s(x, k) 改為 C；不加換手事件。
目標：主 C = (A % 7) + 2（同 run_Hi_experiments.py）；敏感度：其餘 6 個 mmWave cell 全試。
偵測：窗 k 或 k+1 之 D2 violated（乾淨 D2 違反 = 0 時，等同該 UE 被判 teleport；只重算該 UE）。
另報：需等下一窗定案者、同窗版本之偵測、附帶誤判（k、k+1 以外之窗新增 teleport）、附近真實換手數之分層。
"""
import os, sys, json, argparse, collections
import ho_fusion as H

ap = argparse.ArgumentParser()
ap.add_argument("--root", required=True); ap.add_argument("--fmt", default="D50PH_ues50_t300_seed{seed}_aux")
ap.add_argument("--seeds", default="4200,4201,4202,4203,4204,4205,4206,4207"); ap.add_argument("--out", required=True)
a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
N = 300
SAME = lambda k: ({k}, {k})


def per_ue(s, evs, fn=None):
    return H.d2_eval(s, evs, N, fn)


res = {"design": __doc__, "seeds": {}}
tot = collections.Counter(); strata = collections.defaultdict(lambda: [0, 0])
for sd in a.seeds.split(","):
    D = H.load_seed(os.path.join(a.root, a.fmt.format(seed=sd)))
    serv, events = D["serv"], D["events"]
    full = H.d2_eval(serv, events, N)
    if any(full[k]["verdict"] == "violated" for k in full):
        raise SystemExit(f"✗ {sd}: 乾淨 D2 違反不為 0，本設計之等價前提不成立，停止")
    ue_ev = collections.defaultdict(list)
    for e in events: ue_ev[e[1]].append(e)
    c = collections.Counter()
    for i in sorted({i for k in serv for i in serv[k]}):
        for k in range(1, N - 1):
            A = serv[k - 1].get(i)
            if A is None or serv[k].get(i) != A or serv[k + 1].get(i) != A:
                continue
            base = {kk: ({i: serv[kk][i]} if i in serv[kk] else {}) for kk in range(N)}
            near = sum(1 for e in ue_ev[i] if k - 1 <= e[4] <= k + 2)
            for C in sorted(H.MMW - {A}):
                main = (C == (A % 7) + 2)
                s2 = dict(base); s2[k] = {i: C}
                r = per_ue(s2, ue_ev[i])
                det = r[k]["verdict"] == "violated" or r[k + 1]["verdict"] == "violated"
                coll = sum(1 for kk in r if kk not in (k, k + 1) and r[kk]["verdict"] == "violated")
                tag = "main" if main else "alt"
                c[tag + "_n"] += 1; c[tag + "_det"] += det; c[tag + "_collateral_windows"] += coll
                if main:
                    c["main_det_needs_wait"] += det and r[k]["verdict"] != "violated"
                    rs = per_ue(s2, ue_ev[i], SAME)
                    c["main_same_det"] += rs[k]["verdict"] == "violated" or rs[k + 1]["verdict"] == "violated"
                    b = "0" if near == 0 else "1-2" if near <= 2 else "3-5" if near <= 5 else "6+"
                    strata[b][0] += 1; strata[b][1] += det
    c["eligible_frac"] = round(c["main_n"] / sum(1 for k in range(1, N - 1) for i in serv[k]), 4)
    res["seeds"][sd] = dict(c); tot.update({k: v for k, v in c.items() if k != "eligible_frac"})
    print(sd, dict(c), flush=True)
res["total"] = dict(tot)
res["total"]["main_tpr"] = round(tot["main_det"] / tot["main_n"], 4)
res["total"]["alt_tpr"] = round(tot["alt_det"] / tot["alt_n"], 4)
res["total"]["main_same_tpr"] = round(tot["main_same_det"] / tot["main_n"], 4)
res["by_nearby_events"] = {b: dict(n=v[0], det=v[1], tpr=round(v[1] / v[0], 4)) for b, v in sorted(strata.items())}
json.dump(res, open(os.path.join(a.out, "d2_injection.json"), "w"), indent=1, ensure_ascii=False)
print(json.dumps({k: res[k] for k in ("total", "by_nearby_events")}, ensure_ascii=False, indent=1))
