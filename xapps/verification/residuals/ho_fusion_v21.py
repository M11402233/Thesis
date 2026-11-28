#!/usr/bin/env python3
"""ho_fusion_v21.py — 防禦規格 v2 §13.4：v2 ＋ 初始可信歸屬（建立／更新／失效）。不改 ho_fusion_v2.py。
初始歸屬只取代 v2 `attribute()` 之「無過去事件」情形；其餘與 v2 相同（回歸檢查：init 為空時與 run_seed_v2 逐位相同）。"""
import collections
import ho_fusion as H
import ho_fusion_v2 as V

ALL, N = V.ALL, V.N


def parse_anchor(path):
    """R12_anchor_events.txt → [(t_ns, event, imsi, a, b)]；imsi = 0（尚未綁定 UE 之 context）略去（§13.4 註）。"""
    out = []
    for x in open(path):
        if not x.strip() or x.startswith("%"):
            continue
        t, e, i, a, b = x.rstrip("\n").split("\t")
        if int(i) != 0:
            out.append((int(t), e, int(i), int(a), int(b)))
    return out


def init_timeline(anchor, T, anchor_lists, dA=0, n_win=N):
    """回傳 {imsi: [ia_0 … ia_{n−1}]}，ia_k = 窗 k 可用之初始歸屬 cell 或 None。
    建立：UE_INIT_ACCESS(x, c) 且其前最近 CMD_CONNECT(x) 目標 = c；可用自窗 align(t) + dA。
    失效：CMD_SWITCH(x, 0)、UE_REMOVED(x) 自窗 align(t) + dA 起；錨點名單不含 x 之窗起（同窗即知）。失效後不恢復，直到新的建立事件。
    anchor_lists：{k: set(imsi)}（錨點 RRC 名單）。"""
    last_cmd, ev = {}, collections.defaultdict(list)          # ev[x] = [(window, 'set', c) | (window, 'clear', None)]
    stats = collections.Counter()
    for t, e, x, a, b in sorted(anchor):
        w = H.align(t, T) + dA
        if e == "CMD_CONNECT":
            last_cmd[x] = a
        elif e == "UE_INIT_ACCESS":
            if last_cmd.get(x) == a:
                ev[x].append((w, "set", a)); stats["established"] += 1
            else:
                ev[x].append((w, "clear", None)); stats["init_cmd_mismatch"] += 1
        elif (e == "CMD_SWITCH" and a == 0) or e == "UE_REMOVED":
            ev[x].append((w, "clear", None)); stats["invalidated_" + e] += 1
    tl = {}
    for x, E in ev.items():
        E.sort(key=lambda z: (z[0], z[1] == "set"))          # 同窗：先失效後建立
        cur, j, row = None, 0, []
        for k in range(n_win):
            while j < len(E) and E[j][0] <= k:
                cur = E[j][2] if E[j][1] == "set" else None; j += 1
            if cur is not None and x not in anchor_lists.get(k, set()):
                cur = None; stats["invalidated_absent_from_anchor"] += 1
            row.append(cur)
        tl[x] = row
    return tl, dict(stats)


def attribute_v21(ev_x, k, ia):
    """同 V.attribute，但無過去事件時改用初始歸屬 ia（None = 無）。"""
    cur = [(a, b) for w, a, b in ev_x if w in (k, k + 1)]
    past = [b for w, a, b in ev_x if w <= k - 1]
    if not cur and past:
        return past[-1], frozenset({past[-1]})
    if not cur:
        return (ia, frozenset({ia})) if ia is not None else (None, ALL)
    base = {past[-1]} if past else ({ia} if ia is not None else set())
    return None, frozenset({c for ab in cur for c in ab} | base)


def ci_scope_v21(mm_lists, anchor, ev, k, init):
    union = set().union(*mm_lists.values()) if mm_lists else set()
    located, held = set(), set()
    d = collections.Counter()
    for i in union - anchor:
        located |= {c for c, s in mm_lists.items() if i in s}; d["extra"] += 1
    for i in anchor - union:
        ia = init[i][k] if i in init else None
        c, cand = attribute_v21(ev.get(i, []), k, ia)
        if c is not None:
            located.add(c); d["missing_located"] += 1
        else:
            held |= cand; d["missing_unlocated"] += 1
    return located, held - located, d


def run_seed_v21(D, scale, base, init, d2_policy="now"):
    """與 V.run_seed_v2 逐行相同，唯 ci_scope → ci_scope_v21（init = init_timeline 之結果；{} 時等同 v2）。"""
    import zt_kpm_xapp as X
    d2 = H.d2_eval(D["serv"], D["events"], N, policy=d2_policy)
    runs, binds, _ = H.d1_track(D["serv"], D["mmrx"], N)
    ev = V.index_events(D["events"])
    streak = collections.defaultdict(int)
    ann = []
    for k in range(N):
        mm, anc = D["ci"][k]
        located, held, _ = ci_scope_v21(mm, anc, ev, k, init)
        d2_held = V.d2_scope(d2[k]["teleports"], D["ci"][k - 1][1], anc) if k and d2[k]["teleports"] else set()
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
