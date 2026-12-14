"""新 seed（4208–4215）逐 seed 表，口徑同 e33s2_newseed.seed_cell／fold_cells：
fold 之超出量 = 3 個訓練 seed 之平均（相對同 fold 之 D0）；取 cap_basis 所列各基準中最大者；fold 合格 = 兩項皆 ≤ 0。
報：E（8 fold 中位數）、合格 fold 數、兩項超出量（每千份乾淨報告）於 8 個 fold 之中位數與最大值。
只讀 data/results/phase2/e33s2_newseed/newseed_report.json；輸出同目錄 newseed_per_seed_table.json。"""
import json, statistics as st
d = json.load(open("data/results/phase2/e33s2_newseed/newseed_report.json"))
basis = d["config"].get("cap_basis")
ps, rows = d["main"]["per_seed"], d["rows"]
out = {}
for s in sorted(ps):
    out[s] = {}
    for arm in ("D0", "L", "R"):
        ex = {q: [] for q in ("clean_rej", "clean_nontrust")}
        for f in range(8):
            sel = [rows[s][f"f{f}_t{t}"]["arms"][arm]["excess"] for t in range(3)]
            tags = [g for g in sel[0] if basis != "clean" or g == "clean"]
            for q in ex:
                ex[q].append(1000 * max(st.fmean(e[g][q] for e in sel) for g in tags))
        ok = sum(all(ex[q][f] <= 1e-9 for q in ex) for f in range(8))
        assert ok == ps[s][arm]["ok_folds"], (s, arm, ok, ps[s][arm]["ok_folds"])     # 與報告之合格 fold 數一致
        out[s][arm] = {"E": 100 * ps[s][arm]["E"], "ok_folds": ok, "fold_excess_permille": ex,
                       **{q + "_med": st.median(x) for q, x in ex.items()}, **{q + "_max": max(x) for q, x in ex.items()}}
        o = out[s][arm]
        print(f"{s} {arm:2s} E {o['E']:5.2f}  ok {ok}/8  rej med {o['clean_rej_med']:+6.1f} max {o['clean_rej_max']:+6.1f}  nontrust med {o['clean_nontrust_med']:+6.1f} max {o['clean_nontrust_max']:+6.1f}")
json.dump({"cap_basis": basis, "unit": "per mille of clean reports, excess over same-fold D0", "per_seed": out},
          open("data/results/phase2/e33s2_newseed/newseed_per_seed_table.json", "w"), indent=1)
