#!/usr/bin/env python3
"""ho_fusion_v2.py — 防禦規格 v2 §1–§2＋§10（v1.0 凍結 2026-11-27）。不改 v1（ho_fusion.py）之路徑，只呼叫其函式。"""
import collections
import ho_fusion as H

ALL = frozenset(H.MMW)
N = 300


def index_events(events):
    ev = collections.defaultdict(list)
    for t, i, a, b, w in sorted(events):
        ev[i].append((w, a, b))
    return ev


def attribute(ev_x, k):
    """少報之 UE 於窗 k：回傳 (located_cell | None, candidates)。只用可信事件（不看任何 mmWave 名單）。"""
    cur = [(a, b) for w, a, b in ev_x if w in (k, k + 1)]
    past = [b for w, a, b in ev_x if w <= k - 1]
    if not cur and past:
        return past[-1], frozenset({past[-1]})
    if not cur:
        return None, ALL
    return None, frozenset({c for ab in cur for c in ab} | ({past[-1]} if past else set()))


def ci_scope(mm_lists, anchor, ev, k):
    """回傳 (located: set(cell), held: set(cell), detail)"""
    union = set().union(*mm_lists.values()) if mm_lists else set()
    located, held = set(), set()
    d = collections.Counter()
    for i in union - anchor:
        located |= {c for c, s in mm_lists.items() if i in s}; d["extra"] += 1
    for i in anchor - union:
        c, cand = attribute(ev.get(i, []), k)
        if c is not None:
            located.add(c); d["missing_located"] += 1
        else:
            held |= cand; d["missing_unlocated"] += 1
    return located, held - located, d


def d2_scope(teleports, anchor_prev, anchor_cur):
    held = set()
    for t in teleports:
        x = t["imsi"]
        held |= {t["from"], t["to"]} if (x in anchor_prev and x in anchor_cur) else set(ALL)
    return held


def run_seed_v2(D, scale, base, d2_policy="now"):
    import zt_kpm_xapp as X
    d2 = H.d2_eval(D["serv"], D["events"], N, policy=d2_policy)
    runs, binds, _ = H.d1_track(D["serv"], D["mmrx"], N)
    ev = index_events(D["events"])
    streak = collections.defaultdict(int)
    ann = []
    for k in range(N):
        mm, anc = D["ci"][k]
        located, held, _ = ci_scope(mm, anc, ev, k)
        d2_held = d2_scope(d2[k]["teleports"], D["ci"][k - 1][1], anc) if k and d2[k]["teleports"] else set()
        for c in H.MMW:
            streak[c] = streak[c] + 1 if c in located else 0
        cells = D["si"][k]
        members = {c for c in D["serv"][k].values() if c is not None}
        sampled = {c for c, u in cells.items() if c in H.MMW and any(v is not None for v in u.values())}
        r = runs[k]
        levels = {}
        for i, dd in r.items():
            if i not in base:
                continue
            med, sig = base[i]
            z = abs(dd - med) / sig if sig > 0 else 0.0
            lv = 2 if z >= X.TAU_H_REJECT else (1 if z >= X.TAU_H_WARN else 0)
            if lv:
                levels[i] = (lv, z)
        # 受名單異常牽涉之節點即使本窗無成員／樣本亦須有紀錄
        for c in sorted(members | sampled | located):
            if c in cells:
                si, z, peer = X.verify_si(cells, c, scale)
            else:
                si, z, peer = "unavailable", None, None
            d1, d1_ev = X.verify_hi_d1_uebound(levels, r, binds[k], c)
            d1 = "normal" if d1 is None else d1
            own, rid, _ = X.fuse_detail("conserved", 0, si, "normal", d1, d1_ev, c)
            if c in located:
                verdict = "confirmed" if streak[c] >= X.L_C else "suspicious"
                usage, why = "reject", "located"
            elif own == "rejected":
                verdict, usage, why = "confirmed", "reject", rid
            elif c in held or c in d2_held:
                verdict, usage, why = "insufficient", "reject", "hold_timeout_ci" if c in held else "hold_timeout_d2"
            else:
                verdict = {"trusted": "normal", "low-trust": "suspicious", "abstain": "insufficient"}[own]
                usage, why = ("admit" if own == "trusted" else "reject"), rid
            ann.append(dict(window=k, node=c, verdict=verdict, usage=usage, why=why,
                            held=bool(c in held or c in d2_held), own_decision=own,
                            published_at_window=k + 1 if (held or located or d2[k]["pending"]) else k))
    return ann
