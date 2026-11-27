#!/usr/bin/env python3
"""C3_D50PH_paired.py — C3（D-50PH）之逐 seed 報表：以 seed 為單位（每 seed = 7 個 cell 之平均），
並列乾淨告警率、攻擊告警率、lift；可比方法間之配對差值（同 seed 相減）之平均、8 seed 範圍、正號 seed 數、
seed 層級 bootstrap 95% 區間（10,000 次，固定種子）。只讀 C3_v1b.json。usage: C3_D50PH_paired.py IN.json OUT.json"""
import sys, json
import numpy as np

d = json.load(open(sys.argv[1])); P = d["per_seed_samples"]; comp = d["comparable"]
ATK = ["step_x1.2", "step_x1.3", "step_x1.5", "step_x0.9", "step_x0.8", "step_x0.6", "driftDown_0.01", "driftUpCap_0.01"]
SEEDS = sorted(P["M3_peer_lin"]["clean_fpr"])
LABEL = {"M0_Si_original": "原始 S_i（τ_S = 4）", "M1_range": "範圍檢查", "M2_selfref": "自我參照", "M3_peer_lin": "同窗比對（線性，1%）",
         "M4_peer_log2": "同窗比對（對數）", "M5_peer_log_low": "同窗比對（只看下方）", "M6_cusum_low": "CUSUM 下", "M6_cusum_up": "CUSUM 上",
         "M7_prior_lstm": "前作類 LSTM", "M8_sup_lstm": "已知攻擊型態的監督式對照"}
PAIRS = [("M7_prior_lstm", "M3_peer_lin"), ("M8_sup_lstm", "M3_peer_lin"), ("M5_peer_log_low", "M3_peer_lin"),
         ("M4_peer_log2", "M3_peer_lin"), ("M2_selfref", "M3_peer_lin"), ("M8_sup_lstm", "M5_peer_log_low"), ("M7_prior_lstm", "M4_peer_log2")]
rng = np.random.default_rng(20261127)


def seed_mean(m, key):
    return np.array([float(np.mean(P[m][key][s])) for s in SEEDS])


def boot(x):
    idx = rng.integers(0, len(x), size=(10000, len(x)))
    b = x[idx].mean(1)
    return [round(float(np.quantile(b, 0.025)), 4), round(float(np.quantile(b, 0.975)), 4)]


out = {"unit": "seed（每 seed = 7 個 cell 之平均）", "n_seeds": len(SEEDS), "labels": LABEL, "comparable": comp, "methods": {}, "pairs": {}}
for m in P:
    r = {"clean_alarm_rate": {"mean": round(float(seed_mean(m, "clean_fpr").mean()), 4),
                              "seed_range": [round(float(seed_mean(m, "clean_fpr").min()), 4), round(float(seed_mean(m, "clean_fpr").max()), 4)]}}
    for a in ATK:
        ar, lf = seed_mean(m, a + "|rate"), seed_mean(m, a + "|lift")
        r[a] = {"attack_alarm_rate": round(float(ar.mean()), 4), "lift": round(float(lf.mean()), 4),
                "lift_seed_range": [round(float(lf.min()), 4), round(float(lf.max()), 4)]}
    out["methods"][m] = r
for x, y in PAIRS:
    for a in ATK:
        dif = seed_mean(x, a + "|lift") - seed_mean(y, a + "|lift")
        out["pairs"][f"{x} − {y} | {a}"] = {"mean": round(float(dif.mean()), 4), "seed_range": [round(float(dif.min()), 4), round(float(dif.max()), 4)],
                                           "seeds_positive": int((dif > 0).sum()), "bootstrap95_seed": boot(dif)}
    cf = seed_mean(x, "clean_fpr") - seed_mean(y, "clean_fpr")
    out["pairs"][f"{x} − {y} | clean_fpr"] = {"mean": round(float(cf.mean()), 4), "seed_range": [round(float(cf.min()), 4), round(float(cf.max()), 4)],
                                             "seeds_positive": int((cf > 0).sum())}
json.dump(out, open(sys.argv[2], "w"), indent=1, ensure_ascii=False)
for k, v in out["pairs"].items():
    print(k, v)
