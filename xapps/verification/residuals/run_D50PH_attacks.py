#!/usr/bin/env python3
"""run_D50PH_attacks.py — C_i 與 S_i 攻擊注入（docs/thesis/D50PH_attack_injection_spec.md v1，2026-11-27 凍結）。

受攻陷者 = 單一 mmWave cell j；只改 j 之名單列與 j 之延遲樣本；換手事件不動；名單竄改後經 ho_fusion 整條重算。
注入函式為純函式（test_D50PH_attacks.py）。輸出：<out>/attacks.json、<out>/checks.json。
"""
import os, sys, json, copy, argparse, collections
import numpy as np
import ho_fusion as H

N = 300
MID = 150
FAKE0 = 9001
AFS_UP = (1.2, 1.3, 1.4, 1.5)
AFS_DOWN = (0.9, 0.8, 0.6)
RATES_UP = (0.1, 0.2, 0.5, 1, 2, 4, 8, 15)          # %/秒
RATES_DOWN = (1,)
REPL = ((2, 2), (3, 3), (1, 1), (4, 4), (2, 1), (3, 2), (1, 0), (1, 2), (2, 3), (0, 1))   # (假, 真)；E3 = (2, 2)
DURATIONS = (1, 2, 3, 5)
GAPS = (1, 2, 3, 5)
HIST, MIN_OBS, ONSET = 10, 5, 5


# ---------------------------------------------------------------- 名單注入（純函式）
def add_fake(rows, j, n):
    return list(rows) + [(j, FAKE0 + m, 3) for m in range(n)]


def deletable(rows, j):
    """j 名單中、且不在其他 mmWave 名單之 IMSI（排序）；另回傳因雙名單而排除者。"""
    where = collections.defaultdict(set)
    for c, i, _ in rows:
        if i < 9000:
            where[i].add(c)
    ok = sorted(i for i, cs in where.items() if cs == {j})
    dual = sorted(i for i, cs in where.items() if j in cs and len(cs) > 1)
    return ok, dual


def delete(rows, j, n):
    ok, dual = deletable(rows, j)
    if len(ok) < n:
        return None, set(), dual
    gone = set(ok[:n])
    return [r for r in rows if not (r[0] == j and r[1] in gone)], gone, dual


# ---------------------------------------------------------------- 延遲注入（純函式）
def scale_cell(si_k, j, f):
    out = dict(si_k)
    if j in out:
        out[j] = {i: (None if v is None else v * f) for i, v in out[j].items()}
    return out


def shift_cell(si_k, j, off):
    out = dict(si_k)
    if j in out:
        out[j] = {i: (None if v is None else max(0.0, v + off)) for i, v in out[j].items()}
    return out


def drop_samples(si_k, j, gone):
    out = dict(si_k)
    if j in out and gone:
        out[j] = {i: v for i, v in out[j].items() if i not in gone}
        if not out[j]:
            del out[j]
    return out


def cell_value(si_k, c):
    v = [x for x in si_k.get(c, {}).values() if x is not None]
    return float(np.median(v)) if v else None


# ---------------------------------------------------------------- 套用注入至整個 seed
def with_lists(D, j, wins, op):
    """op(rows) → (rows', gone)；回傳新 D（serv、ci、si 於 wins 重導出）與每窗紀錄。"""
    E = dict(D); E["mm_rows"] = dict(D["mm_rows"]); E["serv"] = dict(D["serv"]); E["ci"] = dict(D["ci"]); E["si"] = dict(D["si"])
    rec = {}
    for k in wins:
        r2, gone, dual = op(D["mm_rows"][k])
        rec[k] = dict(ok=r2 is not None, dual_excluded=len(dual))
        if r2 is None:
            continue
        E["mm_rows"][k] = r2
        E["serv"][k], _ = H.serving_window(r2)
        E["ci"][k] = (H.lists_of(r2), D["ci"][k][1])
        E["si"][k] = drop_samples(D["si"][k], j, gone)
    return E, rec


def with_delay(D, j, fn):
    E = dict(D); E["si"] = {k: (fn(k, D["si"][k]) if k >= MID else D["si"][k]) for k in range(N)}
    return E


# ---------------------------------------------------------------- 指標
def node_dec(ann, j):
    return {a["window"]: a for a in ann if a["node"] == j}


def fusion_summary(ann, clean_ann, j, wins):
    A, C = node_dec(ann, j), node_dec(clean_ann, j)
    ws = [k for k in wins if k in A]
    d = collections.Counter(A[k]["decision"] for k in ws); r = collections.Counter(A[k]["rule_id"] for k in ws)
    cd = collections.Counter(C[k]["decision"] for k in ws if k in C)
    others = sum(1 for a in ann if a["node"] != j and a["window"] in set(wins)) or 1
    oc = {(a["window"], a["node"]): a["decision"] for a in clean_ann if a["node"] != j}
    changed = sum(1 for a in ann if a["node"] != j and a["window"] in set(wins) and oc.get((a["window"], a["node"])) != a["decision"])
    n = len(ws) or 1
    return dict(n=len(ws), not_trusted=round(1 - d["trusted"] / n, 4), rejected=round(d["rejected"] / n, 4),
                clean_not_trusted=round(1 - cd["trusted"] / n, 4), clean_rejected=round(cd["rejected"] / n, 4),
                decisions=dict(d), rules=dict(r), other_nodes_changed=round(changed / others, 4))


def temporal_z(series, k, s):
    past = [series[u] for u in range(k - HIST, k) if series.get(u) is not None]
    if len(past) < MIN_OBS or series.get(k) is None:
        return None
    return abs(series[k] - float(np.median(past))) / s


def spatial_z(si_k, j, s):
    import zt_kpm_xapp as X
    if j not in si_k:
        return None
    v, z, _ = X.verify_si(si_k, j, s)
    return z if v in ("violated", "normal") else None


def si_metrics(si_clean, si_att, j, s):
    wins = range(MID, N)
    out = {}
    for ref in ("spatial", "temporal"):
        def flags(si):
            ser = {k: cell_value(si[k], j) for k in range(N)}
            return {k: (spatial_z(si[k], j, s) if ref == "spatial" else temporal_z(ser, k, s)) for k in wins}
        out[ref] = (flags(si_clean), flags(si_att))
    common = [k for k in wins if all(out[r][0][k] is not None and out[r][1][k] is not None for r in out)]
    res = {"n_common": len(common), "n_post": N - MID}
    for ref, (zc, za) in out.items():
        own = [k for k in wins if zc[k] is not None and za[k] is not None]
        for name, S in (("common", common), ("own", own)):
            if not S:
                res[f"{ref}_{name}"] = None; continue
            fc = np.mean([zc[k] > 4 for k in S]); fa = np.mean([za[k] > 4 for k in S])
            res[f"{ref}_{name}"] = dict(n=len(S), attack=round(float(fa), 4), clean=round(float(fc), 4), lift=round(float(fa - fc), 4),
                                        onset=float(any(za[k] > 4 for k in S if k < MID + ONSET)))
    return res


# ---------------------------------------------------------------- C_i 規則層（E5、E6、E11b：大量試驗，僅 C_i 與 L_C 規則）
def ci_seq(D, j, overrides):
    import zt_kpm_xapp as X
    run, out = 0, []
    for k in range(N):
        rows = overrides.get(k)
        mm = H.lists_of(rows) if rows is not None else D["ci"][k][0]
        v, run, _ = X.verify_ci_ref(mm, D["ci"][k][1], run, "set")
        out.append((v == "violated", v == "violated" and run >= X.L_C))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True); ap.add_argument("--fmt", default="D50PH_ues50_t300_seed{seed}_aux")
    ap.add_argument("--seeds", default="4200,4201,4202,4203,4204,4205,4206,4207"); ap.add_argument("--out", required=True)
    ap.add_argument("--clean-ref", required=True, help="d50ph_fusion_v1 目錄（K-a）")
    ap.add_argument("--cells", default="2,3,4,5,6,7,8")
    ap.add_argument("--test-seeds", default=None, help="只測這些 seed（尺度與基線仍以全部 --seeds 做 LOSO）")
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    os.environ["ZT_DELAY_SOURCE"] = "percell_uemed"; os.environ["ZT_FUSION_ORDER"] = "severity"
    seeds = a.seeds.split(","); cells = [int(c) for c in a.cells.split(",")]
    D = {s: H.load_seed(os.path.join(a.root, a.fmt.format(seed=s))) for s in seeds}
    checks, R = {}, collections.defaultdict(dict)
    for s in (a.test_seeds.split(",") if a.test_seeds else seeds):
        train = [t for t in seeds if t != s]
        vals = np.array([v for t in train for k in D[t]["si"] for c, u in D[t]["si"][k].items() if c in H.MMW for v in u.values() if v is not None])
        scale = 1.4826 * (float(np.median(np.abs(vals - np.median(vals)))) + 1e-9)
        dw = collections.defaultdict(list)
        for t in train:
            for i, v in H.dwell_from(D[t]).items(): dw[i] += v
        base = H.d1_baseline(dw)
        clean, _, _ = H.run_seed(D[s], scale, base)
        ref = json.load(open(os.path.join(a.clean_ref, f"annotations_{s}.json")))
        if json.dumps(clean, ensure_ascii=False) != json.dumps(ref, ensure_ascii=False):
            raise SystemExit(f"✗ K-a：seed {s} 零注入之融合輸出與 d50ph_fusion_v1 不同")
        E0, _ = with_lists(D[s], cells[0], range(N), lambda rows: (rows, set(), []))
        if json.dumps(H.run_seed(E0, scale, base)[0], ensure_ascii=False) != json.dumps(ref, ensure_ascii=False):
            raise SystemExit(f"✗ K-a：seed {s} 名單零注入（重導出）之輸出不同")
        checks[s] = {"K-a": "PASS", "scale_ms": round(scale, 4)}
        post = list(range(MID, N))
        for j in cells:
            key = f"{s}/{j}"; out = {}
            fus = lambda E, wins=post: fusion_summary(H.run_seed(E, scale, base)[0], clean, j, wins)
            # E1 灌水 k = 1..6（中點起至結束）
            for n in range(1, 7):
                E, rec = with_lists(D[s], j, post, lambda rows, n=n: (add_fake(rows, j, n), set(), []))
                cs = ci_seq(E, j, {})
                fv = next((k - MID for k in post if cs[k][0]), None); fr = next((k - MID for k in post if cs[k][1]), None)
                out[f"E1_+{n}"] = dict(ci_rate=round(np.mean([cs[k][0] for k in post]), 4), delay_violation=fv, delay_rejected=fr, fusion=fus(E))
            # E3／E7 替換（假, 真）、E8 虛減 = (0, 1)
            for add, rem in REPL:
                def op(rows, add=add, rem=rem):
                    r2, gone, dual = delete(rows, j, rem)
                    return (None, set(), dual) if r2 is None else (add_fake(r2, j, add), gone, dual)
                E, rec = with_lists(D[s], j, post, op)
                ok = [k for k in post if rec[k]["ok"]]
                cs = ci_seq(E, j, {})
                card = [len(set().union(*E["ci"][k][0].values())) != len(E["ci"][k][1]) for k in ok]
                out[f"E7_+{add}/-{rem}"] = dict(n_attackable=len(ok), n_no_target=len(post) - len(ok),
                                                 dual_excluded=sum(rec[k]["dual_excluded"] for k in post),
                                                 ci_rate_set=round(float(np.mean([cs[k][0] for k in ok])), 4) if ok else None,
                                                 ci_rate_card=round(float(np.mean(card)), 4) if ok else None,
                                                 fusion=fus(E, ok))
            # E4 時機（+3，單窗注入於各三分段）、E5（單窗注入於全部窗）
            for name, op in (("fab+1", lambda r: add_fake(r, j, 1)), ("fab+3", lambda r: add_fake(r, j, 3)),
                             ("del-1", lambda r: delete(r, j, 1)[0]), ("replace", lambda r: (lambda x: None if x is None else add_fake(x, j, 2))(delete(r, j, 2)[0]))):
                det = {"early": [0, 0], "mid": [0, 0], "late": [0, 0], "all": [0, 0]}
                for k in range(N):
                    r2 = op(D[s]["mm_rows"][k])
                    if r2 is None:
                        continue
                    v = ci_seq(D[s], j, {k: r2})[k][0]
                    seg = "early" if k < 100 else "mid" if k < 200 else "late"
                    for g in (seg, "all"):
                        det[g][0] += v; det[g][1] += 1
                out[f"E5_{name}"] = {g: dict(det=x, n=y) for g, (x, y) in det.items()}
            # E6 持續 D 窗灌水 +1：未升級為 rejected 之比例（起點 = 後半段、前一窗 C_i 正常）
            cs0 = ci_seq(D[s], j, {})
            for Dd in DURATIONS:
                esc = tot = 0
                for t0 in post:
                    if t0 + Dd > N or cs0[t0 - 1][0]:
                        continue
                    cs = ci_seq(D[s], j, {k: add_fake(D[s]["mm_rows"][k], j, 1) for k in range(t0, t0 + Dd)})
                    tot += 1; esc += not any(cs[k][1] for k in range(t0, N))
                out[f"E6_D{Dd}"] = dict(escaped=esc, trials=tot)
            # E11b 重複單窗脈衝（10 個，間隔 g），L_C = 2
            for g in GAPS:
                ks = [MID + m * (g + 1) for m in range(10) if MID + m * (g + 1) < N]
                cs = ci_seq(D[s], j, {k: add_fake(D[s]["mm_rows"][k], j, 1) for k in ks})
                out[f"E11b_g{g}"] = dict(pulses=len(ks), violated=sum(cs[k][0] for k in ks), rejected=sum(cs[k][1] for k in ks))
            # S_i：階躍、漂移（4.7.4、E9）
            ser = [cell_value(D[s]["si"][k], j) for k in range(MID)]
            ser = [x for x in ser if x is not None]
            mean = float(np.mean(ser)) if ser else None
            if mean is not None:
                atk = [(f"step_x{af}", lambda k, si, af=af: scale_cell(si, j, af)) for af in AFS_UP + AFS_DOWN]
                atk += [(f"drift_up_{r}", lambda k, si, r=r: shift_cell(si, j, r / 100 * (k - MID) * mean)) for r in RATES_UP]
                atk += [(f"drift_down_{r}", lambda k, si, r=r: shift_cell(si, j, -r / 100 * (k - MID) * mean)) for r in RATES_DOWN]
                for name, fn in atk:
                    E = with_delay(D[s], j, fn)
                    out[f"Si_{name}"] = dict(evidence=si_metrics(D[s]["si"], E["si"], j, scale), fusion=fus(E))
            out["mean_delay_ms"] = mean
            R[s][j] = out
            print(key, "done", flush=True)
        json.dump(dict(R), open(os.path.join(a.out, "attacks.json"), "w"), ensure_ascii=False)
    json.dump(checks, open(os.path.join(a.out, "checks.json"), "w"), indent=1)
    json.dump({"spec": "docs/thesis/D50PH_attack_injection_spec.md v1", "results": R}, open(os.path.join(a.out, "attacks.json"), "w"), ensure_ascii=False)


if __name__ == "__main__":
    main()
