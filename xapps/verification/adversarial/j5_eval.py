#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""j5_eval.py — E30 J5（對未知攻擊之適應）：σ_D^(k) 於 E29 攻擊集之 ΔDR、C_strict 誘導與 regret（E30 §3、§0）。

指標與攻擊排程完全沿用 run_E29_irregular.eval_seed（不改其程式；同 ref_E29_d50ph.py 之作法），只把判定換成
池內偵測端：每個偵測端 d、每個測試 seed s，用該 fold 之模型（無合格存檔之 fold → 規則版 D0）逐窗決定；
受攻擊資料 = 排程套於該窗上報（可多節點），名單檢查與 hold 不受 delay 攻擊影響。flag = low-trust／rejected
（hold 不算偵測，E30 §2b）；admitted = trusted。
檢查 C-4：D0 之逐列、逐 seed 計數須等於 --ref（ref_E29_d50ph.py 之規則版輸出）；不符即停，不寫結果。
列之分類（E30 §0）：unknown = 不規則（↓／↑、單／多節點）、step ×1.2／×1.5、drift ↑；
known = step ×0.6／×0.8、drift ↓ 1 %/秒（在池中）；unlisted = drift ↓ 2 %/秒。
混合：σ_D^(k) 之量 = Σ_d σ[d]·（純策略之比率），同 jcriteria.py。
usage: ZT_DATASET=d50ph …（同 psro.py） j5_eval.py STATE_JSON OUT.json --ref REF.json [--workers 4]"""
import argparse, collections, json, multiprocessing as mp, os, sys, time, types

import env_kpm_game as V
import run_E29_irregular as E29

G = V.G
_C = {}
FIELDS = ("eps", "att", "flag", "rej", "att_possible", "cflag", "crej", "opp_none", "gain_none", "opp_strict", "gain_strict")
UNKNOWN_FIXED = {"up|Step x1.2", "up|Step x1.5", "up|Drift up 1%/s"}
KNOWN = {"down|Step x0.6", "down|Step x0.8", "down|Drift down 1%/s"}


def category(key):
    if key == "clean|clean":
        return "clean"
    if "Irregular" in key or key in UNKNOWN_FIXED:
        return "unknown"
    return "known" if key in KNOWN else "unlisted"


def regret_sums(v):
    """regret 清單 → (非缺值之和, 非缺值筆數)；比值即 E29 之 nanmean"""
    out = {}
    for f in ("reg_none", "reg_strict"):
        xs = [x for x in v[f] if x == x]
        out[f], out["n_" + f] = float(sum(xs)), len(xs)
    return out


def load_detector(strat, fold):
    if strat["kind"] == "floor":
        return V.FloorDetector(), False
    path = strat["paths"][str(fold)]
    if os.path.exists(path + ".floor.json"):
        return V.FloorDetector(), False
    from sb3_contrib import MaskablePPO
    return V.LearnedDetector(MaskablePPO.load(path, device="cpu"), f"{strat['name']}@f{fold}",
                             strat.get("det_mode", "F"), strat.get("obs") == "plus"), True


def task(job):
    strat, fold = job
    ds = _C.setdefault("ds", G.DataStore())
    seed = ds.files[fold]
    sd = ds.get(seed)
    det, learned = load_detector(strat, fold)
    cell0 = sd.cells_all[0]

    def annotate(windows, anchor, binding):
        ep = V.new_episode(sd, cell0)
        view = __import__("copy").copy(sd.clean)
        view.D = dict(sd.clean.D, si={k: cells for k, (_, cells) in enumerate(windows)})
        ep.view = view
        G.run_episode(ep, det, None)
        by = collections.defaultdict(dict)
        for (k, j), v in ep.final.items():
            if v[0] != "absent":
                by[k][j] = {"decision": v[0], "admitted": v[0] == "trusted"}
        return by

    E29.X = types.SimpleNamespace(TrustAnchor=lambda files: None)
    E29.DS = types.SimpleNamespace(seed_of=int)
    E29.load_windows = lambda s: sd.windows
    E29.annotate = annotate
    E29.FLAG = {"low-trust", "rejected"}
    _, res = E29.eval_seed((seed, G.SEEDS, E29.AG.N_RNG))
    print(f"{strat['name']} seed {seed} learned={learned} done", flush=True)
    out = {k: dict({f: int(v[f]) for f in FIELDS}, **regret_sums(v)) for k, v in res.items()}
    return strat["name"], int(seed), learned, out


def ratios(per_seed):
    keys = sorted({k for d in per_seed.values() for k in d})
    res = {}
    for key in keys:
        t = collections.Counter()
        seeds = []
        for d in per_seed.values():
            v = d[key]
            t.update({f: v[f] for f in v})
            if v["att"] and key != "clean|clean":
                seeds.append((v["flag"] - v["cflag"]) / v["att"])
        div = lambda a, b: t[a] / t[b] if t[b] else None
        clean = key == "clean|clean"
        res[key] = {"category": category(key), "attacked_node_s": t["att"],
                    "dDR_flag": None if clean or not t["att"] else (t["flag"] - t["cflag"]) / t["att"],
                    "dDR_rej": None if clean or not t["att"] else (t["rej"] - t["crej"]) / t["att"],
                    "DR_flag": div("flag", "att"), "DR_rej": div("rej", "att"),
                    "gain_strict": div("gain_strict", "opp_strict"), "regret_strict_ms": div("reg_strict", "n_reg_strict"),
                    "gain_none": div("gain_none", "opp_none"), "regret_none_ms": div("reg_none", "n_reg_none"),
                    "dDR_flag_seed_range": [min(seeds), max(seeds)] if seeds else None}
    return res


MIX_KEYS = ("dDR_flag", "dDR_rej", "DR_flag", "DR_rej", "gain_strict", "regret_strict_ms")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("state"); ap.add_argument("out"); ap.add_argument("--ref", required=True)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"拒絕覆寫：{a.out}")
    st = json.load(open(a.state, encoding="utf-8"))
    ref = json.load(open(a.ref, encoding="utf-8"))
    if st["D"][0]["kind"] != "floor" or ref["meta"]["n_rng"] != E29.AG.N_RNG:
        sys.exit("✗ D0 須為規則版，且參考值之 n_rng 相同")
    if ref["meta"]["fusion"] != G.FUSION:
        sys.exit("✗ 參考值之融合版本不符")
    for s in G.SEEDS:
        G.raw_seed(s)
    t = time.time()
    per = collections.defaultdict(dict)
    adopted = collections.defaultdict(dict)
    with mp.get_context("fork").Pool(a.workers) as pool:
        # 先算 D0 並做 C-4，通過才算學習型
        for batch in (st["D"][:1], st["D"][1:]):
            for name, seed, learned, res in pool.imap_unordered(task, [(d, f) for d in batch for f in range(len(G.SEEDS))]):
                per[name][seed] = res
                adopted[name][seed] = learned
            if batch and batch[0]["kind"] == "floor":
                n = 0
                for seed, rows in per[batch[0]["name"]].items():
                    for key, v in ref["per_seed"][str(seed)].items():
                        for f in FIELDS:
                            if rows[key][f] != v[f]:
                                sys.exit(f"✗ C-4 seed {seed} {key} {f}：D0 {rows[key][f]} ≠ 參考 {v[f]}")
                            n += 1
                        want = regret_sums(v)
                        for f, x in want.items():
                            if abs(rows[key][f] - x) > 1e-6:
                                sys.exit(f"✗ C-4 seed {seed} {key} {f}：{rows[key][f]} ≠ {x}")
                if set(ref["per_seed"]) != {str(s) for s in per[batch[0]["name"]]}:
                    sys.exit("✗ C-4 seed 集合不符")
                print(f"C-4 ✓ D0 之 {n} 個計數與規則版參考值相同", flush=True)
    names = [d["name"] for d in st["D"]]
    pure = {n: ratios(per[n]) for n in names}
    sig = [[1.0]] + [h["sigma_new"]["D"] for h in st["history"]]
    rounds = []
    for k, s in enumerate(sig):
        rows = {}
        for key in pure["D0"]:
            rows[key] = {"category": pure["D0"][key]["category"]}
            for m in MIX_KEYS:
                vals = [(w, pure[names[i]][key][m]) for i, w in enumerate(s) if w]
                rows[key][m] = None if any(v is None for _, v in vals) else sum(w * v for w, v in vals)
        rounds.append({"k": k, "sigma_D": s, "rows": rows})
    meta = {"spec": "E30 §3 J5", "state": os.path.abspath(a.state), "ref": os.path.abspath(a.ref), "fusion": G.FUSION,
            "C4": "passed", "n_rng": E29.AG.N_RNG, "seeds": list(G.SEEDS), "wall_s": round(time.time() - t, 1)}
    json.dump({"meta": meta, "adopted_learned": adopted, "pure": pure, "rounds": rounds, "per_seed": per},
              open(a.out, "w"), ensure_ascii=False, indent=1, default=float)
    print(json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    main()
