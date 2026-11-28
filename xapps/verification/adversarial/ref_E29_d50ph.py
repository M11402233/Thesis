# -*- coding: utf-8 -*-
"""ref_E29_d50ph.py — D-50PH 之 E29 Rule 欄（取代 E30 C-4 原指向 30 UE 結果者；規則版、融合版本未凍結前屬開發用）。
指標與排程完全沿用 run_E29_irregular.eval_seed（不改其程式），只替換其資料來源與判定：
  windows = ho_fusion 之 si；判定 = run_seed_v21（init = {} 即 v2）；尺度與 D1 基線留該 seed。
決策類別：why = located → rejected；否則 held → hold；否則 own_decision。flag = low-trust／rejected（hold 不算偵測，E30 §2b）；
admitted = trusted。另以同一批判定重放一次、flag 改為 {hold}，得受攻擊 (node, s) 之 hold 比例。
usage: ZT_DATASET=d50ph …（同 check_game_hf） ref_E29_d50ph.py OUT.json [--workers n]"""
import argparse, collections, json, multiprocessing as mp, os, sys, time, types
import game_core_hf as G
import ho_fusion_v21 as W
import run_E29_irregular as E

DS_ = None


def task(s):
    sd = DS_.get(s)
    D = sd.clean.D
    memo, replay = [], [False, 0]

    def annotate(windows, anchor, binding):
        if replay[0]:
            out = memo[replay[1]]; replay[1] += 1
            return out
        D2 = dict(D); D2["si"] = {k: cells for k, (_, cells) in enumerate(windows)}
        by = collections.defaultdict(dict)
        for a in W.run_seed_v21(D2, sd.scale, sd.base, sd.init):
            c = "rejected" if a["why"] == "located" else ("hold" if a["held"] else a["own_decision"])
            by[a["window"]][a["node"]] = {"decision": c, "admitted": c == "trusted"}
        memo.append(by)
        return by

    E.X = types.SimpleNamespace(TrustAnchor=lambda files: None)
    E.DS = types.SimpleNamespace(seed_of=int)
    E.load_windows = lambda seed: sd.windows
    E.annotate = annotate
    E.FLAG = {"low-trust", "rejected"}
    _, main_ = E.eval_seed((s, G.SEEDS, E.AG.N_RNG))
    replay[0] = True
    E.FLAG = {"hold"}
    _, hold = E.eval_seed((s, G.SEEDS, E.AG.N_RNG))
    assert replay[1] == len(memo), "重放次數與判定次數不符"
    return int(s), main_, hold


def main():
    global DS_
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"拒絕覆寫：{a.out}")
    DS_ = G.DataStore()
    for s in G.SEEDS:
        G.raw_seed(s)
    t = time.time()
    with mp.get_context("fork").Pool(a.workers) as pool:
        res = pool.map(task, G.SEEDS)
    per = {s: m for s, m, _ in res}
    rows, hrows = E.summarize(per), E.summarize({s: h for s, _, h in res})
    for k, v in rows.items():
        v["hold_share_attacked"] = hrows[k]["DR_flag"]
    meta = {"dataset": "d50ph", "fusion": G.FUSION, "development_fusion_not_frozen": True, "n_rng": E.AG.N_RNG,
            "seeds": G.SEEDS, "wall_s": round(time.time() - t, 1)}
    json.dump({"meta": meta, "rows": rows, "per_seed": per}, open(a.out, "w"), ensure_ascii=False, indent=1, default=float)
    print(json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    main()
