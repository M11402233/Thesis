#!/usr/bin/env python3
"""diag_d2_priority.py — 融合規格 v1 §3.2／§3.3 兩條規則之衝突案例（唯讀診斷，不改判定）。
P-now（現行程式）：先只用 {k−1, k} 找路徑（可為鏈）；找不到才擴到 k+1 並 pending。
P-short（另一讀法）：在 {k−1, k, k+1} 中先找單一事件，再找最短鏈；用到 k+1 之事件即 pending。
衝突案例 = {k−1, k} 只能以鏈解釋、但 k+1 有可解釋之單一事件。比較兩種讀法之 D2 判定、pending 與事件使用。"""
import os, sys, json, collections
import ho_fusion as H

N = 300


def run(serv, events, policy):
    by_ue = collections.defaultdict(list)
    for eid, (t, i, s, g, w) in enumerate(sorted(events)):
        by_ue[i].append((t, s, g, w, eid))
    used, out, cases = set(), {}, []
    for k in range(1, N):
        conf, ext = {k - 1, k}, {k - 1, k, k + 1}
        rank = {k: 0, k - 1: 1, k + 1: 2}
        pend, tele = False, []
        for i in sorted(set(serv.get(k, {})) | set(serv.get(k - 1, {}))):
            A, B = serv.get(k - 1, {}).get(i), serv.get(k, {}).get(i)
            if A is None or B is None or A == B:
                continue
            evs = [e for e in by_ue[i] if e[4] not in used]
            pc = H._find_path(evs, A, B, conf, rank)
            pe = H._find_path(evs, A, B, ext, rank)
            conflict = pc is not None and len(pc) > 1 and pe is not None and len(pe) == 1
            if conflict:
                cases.append(dict(k=k, imsi=i, A=A, B=B, chain_len=len(pc), single_event_window=pe[0][3]))
            if policy == "now":
                path = pc
                if path is None:
                    path = pe; pend = True
            else:
                path = pe
                if path is not None and any(e[3] == k + 1 for e in path):
                    pend = True
                if path is None:
                    pend = True
            if path is None:
                tele.append(i); continue
            used.update(e[4] for e in path)
        out[k] = ("violated" if tele else "normal", pend)
    return out, cases


root, fmt = sys.argv[1], "D50PH_ues50_t300_seed{seed}_aux"
res = {}
for s in sys.argv[2].split(","):
    D = H.load_seed(os.path.join(root, fmt.format(seed=s)))
    a, cases = run(D["serv"], D["events"], "now")
    b, _ = run(D["serv"], D["events"], "short")
    ref = H.d2_eval(D["serv"], D["events"], N)
    if any((ref[k]["verdict"], ref[k]["pending"]) != a[k] for k in a):
        raise SystemExit(f"✗ {s}: P-now 重算與 ho_fusion.d2_eval 不一致")
    res[s] = dict(conflict_transitions=len(cases), conflict_windows=len({c["k"] for c in cases}),
                  verdict_diff_windows=[k for k in a if a[k][0] != b[k][0]],
                  pending_now=sum(p for _, p in a.values()), pending_short=sum(p for _, p in b.values()),
                  violated_now=sum(v == "violated" for v, _ in a.values()), violated_short=sum(v == "violated" for v, _ in b.values()),
                  examples=cases[:3])
    print(s, json.dumps({k: v for k, v in res[s].items() if k != "examples"}), flush=True)
json.dump(res, open(sys.argv[3], "w"), indent=1)
