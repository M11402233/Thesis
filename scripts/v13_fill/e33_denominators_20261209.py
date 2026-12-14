"""E33 第二階段主表之分母核對（2026-12-09；只讀既有報告，不重算評估）。
E      ：report 主欄＝誘導機會窗（有決策且攻擊者之 cell 非真值最佳）中、該 fold 所有比較臂共同之窗上之誘導率；3 個利用者取最高；對 3 個訓練 seed 平均。
E_all  ：同一報告之 E_all_stealth＝全部固定評估窗為分母（無決策計未誘導）；3 個利用者取最高；對 3 個訓練 seed 平均。
avail  ：E_all 所取之利用者下之決策可用率。
彙整：開發 seed＝每 seed 一個 fold → 直接取值；新 seed＝每 seed 8 個 fold → 中位數（同 newseed_report）。最後列 8 seed 平均。"""
import json, statistics as st
R = "data/results/phase2/"
out = {}
for name, f in (("dev", "e33s2_final/report.json"), ("new", "e33s2_newseed/newseed_report.json")):
    d = json.load(open(R + f)); rows = d["rows"]
    groups = {}                                   # seed -> fold -> [rows over t]
    if name == "dev":
        for k, v in rows.items():
            fo, t = k.split("_"); groups.setdefault(v["held"], {}).setdefault(fo, []).append(v)
    else:
        for s, rr in rows.items():
            for k, v in rr.items():
                fo, t = k.split("_"); groups.setdefault(s, {}).setdefault(fo, []).append(v)
    out[name] = {}
    for arm in ("D0", "L", "R"):
        per = {}
        for s, folds in groups.items():
            vals = []
            for fo, rs in folds.items():
                assert len(rs) == 3
                e = st.fmean(r["arms"][arm]["E"] for r in rs)
                ea, av = [], []
                for r in rs:
                    b = r["E_all_stealth"][arm]; i = max(range(len(b["each"])), key=lambda j: b["each"][j]["E_all"])
                    assert abs(b["each"][i]["E_all"] - b["E_all"]) < 1e-12
                    ea.append(b["E_all"]); av.append(b["each"][i]["availability"])
                vals.append((e, st.fmean(ea), st.fmean(av)))
            agg = st.median if name == "new" else (lambda x: x[0])
            per[s] = [100 * agg([v[j] for v in vals]) for j in range(3)]
        rep = d["main"]["per_seed"]
        for s in per:                                 # 與報告主欄一致
            assert abs(per[s][0] - 100 * rep[s][arm]["E"]) < 1e-9, (name, arm, s, per[s][0], rep[s][arm]["E"])
        m = [st.fmean(per[s][j] for s in per) for j in range(3)]
        out[name][arm] = {"per_seed": per, "mean": m}
        print(f"{name} {arm:2s}  E(common opp) {m[0]:6.2f}   E_all {m[1]:6.2f}   availability {m[2]:6.2f}")
json.dump(out, open(R + "e33s2_newseed/e33_denominators.json", "w"), indent=1)
