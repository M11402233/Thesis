#!/usr/bin/env python3
"""run_D50PH_attacks_v11.py — 攻擊規格 v1.1（docs/thesis/D50PH_attack_injection_spec.md §10；使用者 2026-11-27 決定）。
v1 輸出不覆蓋。新增：
  A. E5／E6／E11b 之融合層評估（受測節點之決策、其他節點是否改變）；
  B. 「只刪名單、保留延遲樣本」對照（E7 之刪除組合、E8、E5 del／replace），與 v1 之「整筆刪除」並列；
  C. D2 兩種讀法（now = 現行 §3.3 優先；short = §3.2 優先）之融合層並列：乾淨決策、pending、受影響節點。
"""
import os, sys, json, argparse, collections, multiprocessing as mp
import numpy as np
import ho_fusion as H
import run_D50PH_attacks as A

N, MID = A.N, A.MID
G = {}


def with_lists_keep(D, j, wins, op):
    """同 A.with_lists，但不移除被刪 UE 之延遲樣本（只改名單）。"""
    E = dict(D); E["mm_rows"] = dict(D["mm_rows"]); E["serv"] = dict(D["serv"]); E["ci"] = dict(D["ci"])
    rec = {}
    for k in wins:
        r2, gone, dual = op(D["mm_rows"][k])
        rec[k] = dict(ok=r2 is not None, dual_excluded=len(dual))
        if r2 is None:
            continue
        E["mm_rows"][k] = r2
        E["serv"][k], _ = H.serving_window(r2)
        E["ci"][k] = (H.lists_of(r2), D["ci"][k][1])
    return E, rec


def diff_others(ann, clean_map, j):
    """回傳 (其他節點決策改變之 (窗, 節點) 數, 其他節點變 rejected 之數)"""
    ch = rej = 0
    for a in ann:
        if a["node"] == j:
            continue
        c = clean_map.get((a["window"], a["node"]))
        if c != a["decision"]:
            ch += 1; rej += a["decision"] == "rejected"
    return ch, rej


def task(arg):
    s, j = arg
    D, scale, base, clean = G["D"][s], G["scale"][s], G["base"][s], G["clean"][s]
    cmap = {(a["window"], a["node"]): a["decision"] for a in clean}
    run = lambda E: H.run_seed(E, scale, base)[0]
    node = lambda ann, k: next((a for a in ann if a["node"] == j and a["window"] == k), None)
    out = {}
    # ---- A + B：E5 單窗注入（全部窗）----
    ops = {"fab+1": lambda r: (A.add_fake(r, j, 1), set(), []),
           "fab+3": lambda r: (A.add_fake(r, j, 3), set(), []),
           "del-1": lambda r: A.delete(r, j, 1),
           "replace": lambda r: (lambda x: (None, set(), x[2]) if x[0] is None else (A.add_fake(x[0], j, 2), x[1], x[2]))(A.delete(r, j, 2))}
    variants = [("full", A.with_lists)] + [("keepdelay", with_lists_keep)]
    for name, op in ops.items():
        for vname, wl in variants:
            if vname == "keepdelay" and name.startswith("fab"):
                continue
            c = collections.Counter()
            for k in range(N):
                E, rec = wl(D, j, [k], op)
                if not rec[k]["ok"]:
                    c["no_target"] += 1; continue
                ann = run(E); a = node(ann, k)
                c["n"] += 1
                if a is None:
                    c["node_absent"] += 1; continue
                c["dec_" + a["decision"]] += 1; c["rule_" + a["rule_id"]] += 1
                ch, rj = diff_others(ann, cmap, j); c["other_changed"] += ch; c["other_rejected"] += rj
            out[f"E5_{name}_{vname}"] = dict(c)
    # ---- A：E6 持續 D 窗灌水 +1 ----
    ci0 = A.ci_seq(D, j, {})
    for Dd in A.DURATIONS:
        c = collections.Counter()
        for t0 in range(MID, N):
            if t0 + Dd > N or ci0[t0 - 1][0]:
                continue
            E, _ = A.with_lists(D, j, range(t0, t0 + Dd), lambda r: (A.add_fake(r, j, 1), set(), []))
            ann = run(E)
            mine = {a["window"]: a for a in ann if a["node"] == j}
            c["trials"] += 1
            c["node_rejected_any"] += any(mine[k]["decision"] == "rejected" for k in range(t0, N) if k in mine)
            for k in range(t0, t0 + Dd):
                if k in mine:
                    c["inj_dec_" + mine[k]["decision"]] += 1; c["inj_rule_" + mine[k]["rule_id"]] += 1
            ch, rj = diff_others(ann, cmap, j); c["other_changed"] += ch; c["other_rejected"] += rj
        out[f"E6_D{Dd}"] = dict(c)
    # ---- A：E11b 脈衝 ----
    for g in A.GAPS:
        ks = [MID + m * (g + 1) for m in range(10) if MID + m * (g + 1) < N]
        E, _ = A.with_lists(D, j, ks, lambda r: (A.add_fake(r, j, 1), set(), []))
        ann = run(E); c = collections.Counter(pulses=len(ks))
        for k in ks:
            a = node(ann, k)
            if a is not None:
                c["dec_" + a["decision"]] += 1; c["rule_" + a["rule_id"]] += 1
        ch, rj = diff_others(ann, cmap, j); c["other_changed"] += ch; c["other_rejected"] += rj
        out[f"E11b_g{g}"] = dict(c)
    # ---- B：持續刪除組合之 keepdelay（對照 v1 之 E7 full）----
    post = list(range(MID, N))
    for add, rem in A.REPL:
        if rem == 0:
            continue
        def op(rows, add=add, rem=rem):
            r2, gone, dual = A.delete(rows, j, rem)
            return (None, set(), dual) if r2 is None else (A.add_fake(r2, j, add), gone, dual)
        E, rec = with_lists_keep(D, j, post, op)
        ok = [k for k in post if rec[k]["ok"]]
        cs = A.ci_seq(E, j, {})
        f = A.fusion_summary(run(E), clean, j, ok)
        si_ch = sum(1 for k in ok if E["si"][k] is not D["si"][k])
        out[f"E7_+{add}/-{rem}_keepdelay"] = dict(n_attackable=len(ok), ci_rate_set=round(float(np.mean([cs[k][0] for k in ok])), 4) if ok else None,
                                               si_input_changed_windows=si_ch, fusion=f)
    return s, j, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True); ap.add_argument("--clean-ref", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=10); ap.add_argument("--cells", default="2,3,4,5,6,7,8")
    ap.add_argument("--test-seeds", default=None)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    os.environ["ZT_DELAY_SOURCE"] = "percell_uemed"; os.environ["ZT_FUSION_ORDER"] = "severity"
    seeds = [str(x) for x in range(4200, 4208)]
    D = {s: H.load_seed(os.path.join(a.root, f"D50PH_ues50_t300_seed{s}_aux")) for s in seeds}
    G.update(D=D, scale={}, base={}, clean={})
    tests = a.test_seeds.split(",") if a.test_seeds else seeds
    d2 = {}
    for s in tests:
        train = [t for t in seeds if t != s]
        vals = np.array([v for t in train for k in D[t]["si"] for c, u in D[t]["si"][k].items() if c in H.MMW for v in u.values() if v is not None])
        G["scale"][s] = 1.4826 * (float(np.median(np.abs(vals - np.median(vals)))) + 1e-9)
        dw = collections.defaultdict(list)
        for t in train:
            for i, v in H.dwell_from(D[t]).items(): dw[i] += v
        G["base"][s] = H.d1_baseline(dw)
        clean = H.run_seed(D[s], G["scale"][s], G["base"][s])[0]
        ref = json.load(open(os.path.join(a.clean_ref, f"annotations_{s}.json")))
        if json.dumps(clean, ensure_ascii=False) != json.dumps(ref, ensure_ascii=False):
            raise SystemExit(f"✗ K-a：seed {s} 預設讀法之融合輸出與 d50ph_fusion_v1 不同")
        G["clean"][s] = clean
        # ---- C：D2 兩種讀法於乾淨資料之融合層並列 ----
        sh = H.run_seed(D[s], G["scale"][s], G["base"][s], d2_policy="short")[0]
        cm = {(x["window"], x["node"]): x for x in clean}
        pend = lambda ann: sum(x["d2_pending"] for x in ann)
        d2[s] = dict(node_windows=len(clean),
                     decision_diff=sum(1 for x in sh if cm[(x["window"], x["node"])]["decision"] != x["decision"]),
                     rejected_now=sum(x["decision"] == "rejected" for x in clean), rejected_short=sum(x["decision"] == "rejected" for x in sh),
                     pending_node_windows_now=pend(clean), pending_node_windows_short=pend(sh),
                     pending_windows_now=len({x["window"] for x in clean if x["d2_pending"]}),
                     pending_windows_short=len({x["window"] for x in sh if x["d2_pending"]}))
        print("D2", s, d2[s], flush=True)
    json.dump(d2, open(os.path.join(a.out, "d2_readings_clean.json"), "w"), indent=1)
    cells = [int(c) for c in a.cells.split(",")]
    jobs = [(s, j) for s in tests for j in cells]
    R = collections.defaultdict(dict)
    with mp.get_context("fork").Pool(a.workers) as pool:
        for s, j, out in pool.imap_unordered(task, jobs):
            R[s][j] = out; print(s, j, "done", flush=True)
    json.dump({"spec": "docs/thesis/D50PH_attack_injection_spec.md v1.1 §10", "results": R}, open(os.path.join(a.out, "attacks_v11.json"), "w"), ensure_ascii=False, sort_keys=True)


if __name__ == "__main__":
    main()
