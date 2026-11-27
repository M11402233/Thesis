#!/usr/bin/env python3
"""ho_fusion.py — 含換手資料之融合層（docs/thesis/D50PH_fusion_ho_spec.md v1，2026-11-27 凍結）。

新程式路徑：不改 zt_kpm_xapp.py／percell_source.py 之既有路徑（既有資料集輸出不變）；只呼叫其判定函式
（verify_si、verify_ci_ref、d1 公式、fuse_detail）。
核心函式（pair_events、serving_of、align、d2_eval、d1_track）為純函式，供 test_ho_fusion.py 測試。
用法：ZT_DATASET=d50ph python3 ho_fusion.py --root <seed 目錄之上層> --seeds 4200,...,4207 --out <dir>
   每個 seed 目錄 = aux（含 R9_enb_uemap.txt、DlE2RlcStats_{percell,r11eff}.txt、EnbHandover{Start,End}Stats.txt[.gz]）
"""
import os, sys, json, gzip, bisect, argparse, collections, itertools
import numpy as np

NS = 1_000_000_000
MMW = set(range(2, 9))
SERVE_PRIMARY, SERVE_LEAVING = {3, 6}, {9}
KNOWN_STATES = {3, 6, 7, 9}
MAX_CHAIN = 8


class SpecStop(Exception):
    """規格第 5 節：輸入檢查失敗即停，不調參數。"""


# ---------------------------------------------------------------- 讀檔
def _open(path):
    if os.path.exists(path):
        return open(path)
    if os.path.exists(path + ".gz"):
        return gzip.open(path + ".gz", "rt")
    raise FileNotFoundError(path)


def _rows(path):
    with _open(path) as fh:
        for l in fh:
            if l.strip() and not l.startswith("%"):
                yield l.split()


# ---------------------------------------------------------------- 3.1 事件配對
def pair_events(starts, ends):
    """starts：[(t, imsi, src, tgt)]；ends：[(t, imsi, tgt)]。回傳成功換手 [(t_end, imsi, src, tgt)]（依時間）、未配對 Start 數。
    End 配同 IMSI、同 target、時間 ≤ End、尚未配對之最近一筆 Start。無法配對之 End 或非 mmWave cell → SpecStop。"""
    for t, i, s, g in starts:
        if s not in MMW or g not in MMW:
            raise SpecStop(f"Start 非 mmWave cell：{(t, i, s, g)}")
    pool = collections.defaultdict(list)           # (imsi, tgt) → [(t, idx)] 未配對
    for idx, (t, i, s, g) in enumerate(sorted(starts)):
        pool[(i, g)].append((t, idx, s))
    used, out = set(), []
    for t, i, g in sorted(ends):
        if g not in MMW:
            raise SpecStop(f"End 非 mmWave cell：{(t, i, g)}")
        cand = [(ts, idx, s) for ts, idx, s in pool[(i, g)] if ts <= t and idx not in used]
        if not cand:
            raise SpecStop(f"End 無法配對：{(t, i, g)}")
        ts, idx, s = max(cand)
        used.add(idx)
        out.append((t, i, s, g))
    return sorted(out), len(starts) - len(used)


# ---------------------------------------------------------------- 1. 對齊窗
def align(t_ns, T):
    """T：[T_0, T_1, …]（ns，遞增）。回傳 w 使 t ∈ (T_{w−1}, T_w]；w = 0 為 t ≤ T_0；t > T_last → len(T)。"""
    return bisect.bisect_left(T, t_ns)


# ---------------------------------------------------------------- 2.2 serving
def serving_of(states):
    """states：{cell: state}（該 UE 於 T_k 在各 mmWave cell 名單之 UeManager 狀態）。回傳 (cell | None, reason)。"""
    if any(s not in KNOWN_STATES for s in states.values()):
        return None, "unknown_state"
    p = [c for c, s in states.items() if s in SERVE_PRIMARY]
    if len(p) == 1:
        return p[0], "primary"
    if len(p) > 1:
        return None, "multi_primary"
    l = [c for c, s in states.items() if s in SERVE_LEAVING]
    if len(l) == 1:
        return l[0], "leaving"
    if len(l) > 1:
        return None, "multi_leaving"
    return None, ("joining_only" if states else "not_listed")


def serving_window(rows):
    """rows：[(cell, imsi, state)]（某 T_k 之 mmWave 名單列）→ ({imsi: cell | None}, Counter(reason))"""
    st = collections.defaultdict(dict)
    for c, i, s in rows:
        st[i][c] = s
    out, why = {}, collections.Counter()
    for i, d in st.items():
        out[i], r = serving_of(d)
        why[r] += 1
    return out, why


def lists_of(rows):
    L = collections.defaultdict(set)
    for c, i, _ in rows:
        L[c].add(i)
    return dict(L)


# ---------------------------------------------------------------- 3.2–3.3 D2
def _find_path(evs, A, B, allowed, rank):
    """evs：該 UE 尚未使用之 [(t, src, tgt, w, eid)]（時間序）。找 A→B 之最短路徑；同長取 rank 序、再取時間最早。"""
    ok = [e for e in evs if e[3] in allowed]
    best = None
    for n in range(1, min(MAX_CHAIN, len(ok)) + 1):
        for combo in itertools.combinations(ok, n):     # combinations 保持時間序
            if combo[0][1] != A or combo[-1][2] != B:
                continue
            if any(combo[j][2] != combo[j + 1][1] for j in range(n - 1)):
                continue
            if any(combo[j][0] > combo[j + 1][0] for j in range(n - 1)):
                continue
            key = (tuple(sorted(rank[e[3]] for e in combo)), tuple(e[0] for e in combo))
            if best is None or key < best[0]:
                best = (key, combo)
        if best is not None:
            return best[1]
    return None


def d2_eval(serv, events, n_win, allowed_fn=None, policy="now"):
    """serv：{k: {imsi: cell | None}}；events：[(t_ns, imsi, src, tgt, w)]（成功換手、已對齊）。
    allowed_fn(k) → (確認集合, 擴充集合)；預設主設定 ({k−1, k}, {k−1, k, k+1})；同窗敏感度傳 lambda k: ({k}, {k})。
    回傳 {k: dict(verdict, pending, final_at, teleports, n_moved, n_noneval, chain_only)}。"""
    allowed_fn = allowed_fn or (lambda k: ({k - 1, k}, {k - 1, k, k + 1}))
    by_ue = collections.defaultdict(list)
    for eid, (t, i, s, g, w) in enumerate(sorted(events)):
        by_ue[i].append((t, s, g, w, eid))
    used = set()
    out = {}
    for k in range(n_win):
        r = dict(verdict="normal", pending=False, final_at=k, teleports=[], n_moved=0, n_noneval=0, chain_only=0)
        if k == 0:
            r["verdict"] = "n/a"
            out[k] = r
            continue
        conf, ext = allowed_fn(k)
        rank = {k: 0, k - 1: 1, k + 1: 2}
        for i in sorted(set(serv.get(k, {})) | set(serv.get(k - 1, {}))):
            A, B = serv.get(k - 1, {}).get(i), serv.get(k, {}).get(i)
            if A is None or B is None:
                if A != B:
                    r["n_noneval"] += 1                # 任一未定義 → 不可評估（兩者皆未定義不算轉移）
                continue
            if A == B:
                continue
            r["n_moved"] += 1
            evs = [e for e in by_ue[i] if e[4] not in used]
            if policy == "short":                      # 規格 §8 另一讀法：§3.2 優先（擴充集合內先找最短）
                path = _find_path(evs, A, B, ext, rank)
                if ext != conf and (path is None or any(e[3] not in conf for e in path)):
                    r["pending"] = True
            else:                                      # 現行（v1 結果）：§3.3 優先
                path = _find_path(evs, A, B, conf, rank)
                if path is None and ext != conf:
                    path = _find_path(evs, A, B, ext, rank)
                    r["pending"] = True                # 需 T_{k+1} 才定案（無論最後找到與否）
            if path is None:
                r["teleports"].append({"imsi": i, "from": A, "to": B})
                continue
            used.update(e[4] for e in path)
            if len(path) > 1:
                r["chain_only"] += 1
        if r["pending"]:
            r["final_at"] = k + 1
        r["verdict"] = "violated" if r["teleports"] else "normal"
        out[k] = r
    return out


# ---------------------------------------------------------------- 4. D1
def d1_track(serv, mmrx, n_win):
    """serv：{k: {imsi: cell | None}}；mmrx：{k: set(imsi)}（當窗任一 mmWave cell ΔnRx > 0）。
    回傳 (runs {k: {imsi: d}}, bind {k: {imsi: cell | None}}, dwell_events {imsi: [d]})。"""
    run, bnd = collections.defaultdict(int), {}
    runs, binds, ev = {}, {}, collections.defaultdict(list)
    imsis = set().union(*[set(v) for v in serv.values()]) if serv else set()
    for k in range(n_win):
        S = serv.get(k, {})
        for i in imsis:
            c = S.get(i)
            if c is None:
                run[i] = 0; bnd.pop(i, None)
            elif i in mmrx.get(k, set()):
                if run[i]:
                    ev[i].append(run[i])
                run[i] = 0; bnd.pop(i, None)
            else:
                if run[i] == 0:
                    bnd[i] = serv.get(k - 1, {}).get(i) if k > 0 else None
                run[i] += 1
        runs[k] = {i: d for i, d in run.items() if d > 0}
        binds[k] = {i: bnd.get(i) for i in runs[k]}
    return runs, binds, dict(ev)


def d1_baseline(dwell_lists):
    base = {}
    for i, d in dwell_lists.items():
        if len(d) >= 8:
            m = float(np.median(d)); mad = float(np.median(np.abs(np.array(d) - m)))
            base[i] = (m, 1.4826 * mad if mad > 0 else 1.0)
    return base


# ---------------------------------------------------------------- 每 seed 之輸入
def load_seed(aux, max_window=299):
    import percell_source as PS
    T, states = [], {}
    by_t = collections.defaultdict(list)
    for p in _rows(os.path.join(aux, "R9_enb_uemap.txt")):
        by_t[int(p[0])].append((int(p[1]), int(p[3]), int(p[4])))
    mm_t = {}
    for t in sorted(by_t):
        k = t // NS - 1
        if 0 <= k <= max_window and any(c in MMW for c, _, _ in by_t[t]):
            if k in mm_t:
                raise SpecStop(f"{aux}: 窗 {k} 有兩個 mmWave 名單時點")
            mm_t[k] = t
    if sorted(mm_t) != list(range(max_window + 1)):
        raise SpecStop(f"{aux}: mmWave 名單缺窗")
    T = [mm_t[k] for k in range(max_window + 1)]
    serv, reasons = {}, collections.Counter()
    mm_rows = {k: [r for r in by_t[T[k]] if r[0] in MMW] for k in range(max_window + 1)}
    for k in range(max_window + 1):
        serv[k], why = serving_window(mm_rows[k])
        reasons.update(why)
    starts = [(int(round(float(p[0]) * NS)), int(p[1]), int(p[3]), int(p[4])) for p in _rows(os.path.join(aux, "EnbHandoverStartStats.txt"))]
    ends = [(int(round(float(p[0]) * NS)), int(p[1]), int(p[3])) for p in _rows(os.path.join(aux, "EnbHandoverEndStats.txt"))]
    ho, n_unpaired_start = pair_events(starts, ends)
    events = [(t, i, s, g, align(t, T)) for t, i, s, g in ho]
    near = sum(1 for t, *_ in ho if min(abs(t - x) for x in T[max(0, align(t, T) - 1):align(t, T) + 1] or [10**18]) <= 1_000_000)
    pc = PS.percell_delta(aux, max_window)
    mmrx = {k: {i for (c, i, l), d in pc[k].items() if c != 1 and d[2] > 0} for k in pc}
    si = dict(PS.si_windows(aux, max_window=max_window, _pc=pc, eff=True))
    ci = PS.ci_lists(aux, max_window)
    for name, d in (("si", si), ("ci", ci), ("mmrx", mmrx)):
        if sorted(d) != list(range(max_window + 1)):
            raise SpecStop(f"{aux}: {name} 缺窗")
    for k in range(max_window + 1):                # 名單注入用之重導出須與 percell_source.ci_lists 一致
        if lists_of(mm_rows[k]) != ci[k][0]:
            raise SpecStop(f"{aux}: 窗 {k} 名單重導出與 ci_lists 不一致")
    return dict(T=T, mm_rows=mm_rows, serv=serv, serv_reasons=dict(reasons), events=events, n_ho=len(ho),
                n_unpaired_start=n_unpaired_start, n_near_T=near,
                n_after_last_T=sum(1 for e in events if e[4] > max_window), mmrx=mmrx, si=si, ci=ci)


# ---------------------------------------------------------------- 融合
def run_seed(D, scale, base, n_win=300, d2_policy="now"):
    import zt_kpm_xapp as X
    d2 = d2_eval(D["serv"], D["events"], n_win, policy=d2_policy)
    d2_same = d2_eval(D["serv"], D["events"], n_win, allowed_fn=lambda k: ({k}, {k}))
    runs, binds, _ = d1_track(D["serv"], D["mmrx"], n_win)
    ann, ci_run = [], 0
    stats = collections.Counter()
    for k in range(n_win):
        mm, anc = D["ci"][k]
        ci, ci_run, ci_ev = X.verify_ci_ref(mm, anc, ci_run, "set")
        d2k = d2[k]["verdict"] if d2[k]["verdict"] != "n/a" else "normal"
        cells = D["si"][k]
        members = {c for c in D["serv"][k].values() if c is not None}
        sampled = {c for c, u in cells.items() if c in MMW and any(v is not None for v in u.values())}
        r = runs[k]
        evaluable = {i: d for i, d in r.items() if i in base}
        levels = {}
        for i, d in evaluable.items():
            med, sig = base[i]
            z = abs(d - med) / sig if sig > 0 else 0.0
            lv = 2 if z >= X.TAU_H_REJECT else (1 if z >= X.TAU_H_WARN else 0)
            if lv:
                levels[i] = (lv, z)
        stats["absent_ue_windows"] += len(r); stats["absent_evaluable"] += len(evaluable)
        for c in sorted(members | sampled):
            if c in cells:
                si, z, peer = X.verify_si(cells, c, scale)
            else:
                si, z, peer = "unavailable", None, None
            d1, d1_ev = X.verify_hi_d1_uebound(levels, r, binds[k], c)
            d1 = "normal" if d1 is None else d1
            decision, rule_id, also = X.fuse_detail(ci, ci_run, si, d2k, d1, d1_ev, c)
            ann.append(dict(window=k, node=c, decision=decision, rule_id=rule_id, also_matched=also,
                            C_i=ci, S_i=si, z_S=z, peer=peer, H_i_D2=d2[k]["verdict"], H_i_D1=d1,
                            d2_pending=d2[k]["pending"], published_at_window=d2[k]["final_at"],
                            evidence_gate=(si == "unavailable"),
                            d1_noneval_ues=sum(1 for i in r if i not in base and binds[k].get(i) == c),
                            evidence={k_: v for k_, v in (("C_i", ci_ev), ("D1", d1_ev)) if v}))
    pend = [k for k in range(n_win) if d2[k]["pending"]]
    summ = dict(
        n_annotations=len(ann),
        decisions=dict(collections.Counter(a["decision"] for a in ann)),
        rules=dict(collections.Counter(a["rule_id"] for a in ann)),
        evidence_gate=sum(a["evidence_gate"] for a in ann),
        d2=dict(violated=sum(d2[k]["verdict"] == "violated" for k in d2),
                moved=sum(d2[k]["n_moved"] for k in d2), noneval_transitions=sum(d2[k]["n_noneval"] for k in d2),
                chain_only_transitions=sum(d2[k]["chain_only"] for k in d2),
                pending_windows=len(pend), pending_frac=round(len(pend) / (n_win - 1), 4),
                pending_final_normal=sum(d2[k]["verdict"] == "normal" for k in pend),
                pending_final_violated=sum(d2[k]["verdict"] == "violated" for k in pend)),
        d2_same_window=dict(violated=sum(d2_same[k]["verdict"] == "violated" for k in d2_same)),
        d1=dict(baseline_ues=len(base), **stats),
    )
    return ann, summ, d2


def dwell_from(D, n_win=300):
    return d1_track(D["serv"], D["mmrx"], n_win)[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True); ap.add_argument("--fmt", default="D50PH_ues50_t300_seed{seed}_aux")
    ap.add_argument("--seeds", default="4200,4201,4202,4203,4204,4205,4206,4207"); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.environ.setdefault("ZT_DELAY_SOURCE", "percell_uemed")
    os.environ["ZT_FUSION_ORDER"] = "severity"
    if os.environ["ZT_DELAY_SOURCE"] != "percell_uemed":
        raise SystemExit("ZT_DELAY_SOURCE 須為 percell_uemed")
    os.makedirs(a.out, exist_ok=True)
    seeds = a.seeds.split(",")
    D = {}
    for s in seeds:
        D[s] = load_seed(os.path.join(a.root, a.fmt.format(seed=s)))
        print("loaded", s, {k: D[s][k] for k in ("n_ho", "n_unpaired_start", "n_near_T", "n_after_last_T", "serv_reasons")}, flush=True)
    import zt_kpm_xapp as X
    if X.FUSION_ORDER != "severity":
        raise SystemExit("融合序須為 severity")
    res = {"spec": "docs/thesis/D50PH_fusion_ho_spec.md v1", "seeds": {}}
    for s in seeds:
        train = [t for t in seeds if t != s]
        vals = np.array([v for t in train for k in D[t]["si"] for c, u in D[t]["si"][k].items() if c in MMW
                         for v in u.values() if v is not None])
        scale = 1.4826 * (float(np.median(np.abs(vals - np.median(vals)))) + 1e-9)
        dw = collections.defaultdict(list)
        for t in train:
            for i, v in dwell_from(D[t]).items():
                dw[i] += v
        base = d1_baseline(dw)
        ann, summ, d2 = run_seed(D[s], scale, base)
        summ.update(scale_ms=round(scale, 4), inputs={k: D[s][k] for k in ("n_ho", "n_unpaired_start", "n_near_T", "n_after_last_T", "serv_reasons")})
        res["seeds"][s] = summ
        with open(os.path.join(a.out, f"annotations_{s}.json"), "w") as fh:
            json.dump(ann, fh, ensure_ascii=False)
        print(s, json.dumps(summ, ensure_ascii=False), flush=True)
    json.dump(res, open(os.path.join(a.out, "summary.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    try:
        main()
    except SpecStop as e:
        raise SystemExit(f"✗ 輸入檢查未過（規格 §5，停止）：{e}")
