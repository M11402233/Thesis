#!/usr/bin/env python3
"""m4（嚴格審稿 minor 4）：逐窗 TPR@固定 FPR。只讀既有輸出，不重跑任何偵測器：
  開發 seed：data/results/phase2/d50ph_C3_v1/C3_v1b.json（C3，8 seed × 7 cell = 56 樣本）
  held-out ：data/results/phase2/e39_external/L1/L1.json（E39 L1，8 seed）
定義（C3_same_condition_comparison_spec_v0.md §新增指標）：rate = 攻擊後半段之逐窗告警率；攻擊自後半段起每窗皆被竄改，
故 rate = 逐 (節點, 窗) 之 TPR；clean_fpr = 乾淨序列之逐窗誤報率；lift = rate − 同序列乾淨後半段告警率。
括號 = 8 個 seed 平均之最小–最大。只列 clean_fpr 落於 0.5–2 % 之可比方法（檔內 comparable 旗標）。
輸出 data/results/phase2/m4_tpr/（存在即拒絕覆寫）。"""
import json, os, sys

OUT = "data/results/phase2/m4_tpr/"
ATT = [("step_x1.5", "×1.5"), ("step_x1.2", "×1.2"), ("step_x0.9", "×0.9"), ("step_x0.8", "×0.8"), ("step_x0.6", "×0.6"),
       ("driftDown_0.01", "drift↓ 1%/s"), ("driftUpCap_0.01", "drift↑ 1%/s")]
NAME = {"M2_selfref": "Self-reference (10 s)", "M3_peer_lin": "Peer, linear", "M4_peer_log2": "Peer, two-sided",
        "M5_peer_log_low": "Peer, one-sided (low)", "M7_prior_lstm": "LSTM, amplification only", "M8_sup_lstm": "LSTM, both directions",
        "M0_SR_Si": "S_i (tau_S = 4)", "X-L_sup_lstm": "X-L supervised LSTM", "X-A_alimohammadi": "X-A Alimohammadi-type",
        "X-R_marrs": "X-R Rogue-Cell-type"}


def cell(d, key):
    x = d.get(key)
    return None if x is None else (x["mean"], x["seed_min"], x["seed_max"])


def table(res, comp, title, lines, rows):
    lines.append(f"## {title}")
    lines.append("| method | clean FPR | " + " | ".join(a for _, a in ATT) + " |")
    lines.append("|---|---|" + "---|" * len(ATT))
    for m, d in res.items():
        if not comp.get(m, False):
            continue
        f = d["clean_fpr"]
        row = [NAME.get(m, m), f"{f['mean']:.3f}"]
        for k, a in ATT:
            c = cell(d, k + "|rate")
            l = cell(d, k + "|lift")
            row.append("–" if c is None else f"{c[0]:.3f} ({c[1]:.3f}–{c[2]:.3f})")
            rows.append(dict(set=title, method=m, attack=k, tpr=c[0] if c else None, tpr_min=c[1] if c else None, tpr_max=c[2] if c else None,
                             lift=l[0] if l else None, clean_fpr=f["mean"], clean_fpr_min=f["seed_min"], clean_fpr_max=f["seed_max"]))
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")


def main():
    if os.path.exists(OUT):
        sys.exit("拒絕覆寫 " + OUT)
    dev = json.load(open("data/results/phase2/d50ph_C3_v1/C3_v1b.json"))
    ho = json.load(open("data/results/phase2/e39_external/L1/L1.json"))
    lines, rows = [], []
    table(dev["results"], dev["comparable"], "Development seeds 4200–4207 (C3, 56 samples): per-window TPR at calibrated clean FPR", lines, rows)
    table(ho["results"], ho["comparable"], "Held-out seeds 4208–4215 (E39 L1): per-window TPR at calibrated clean FPR", lines, rows)
    # 一致性：輸出檔之 lift 定義為 rate − clean_fpr，故 TPR − lift ≡ clean FPR 為定義恆等式（非獨立驗證）；此處只確認表中 TPR 與檔內 lift 同源。
    gap = [abs((r["tpr"] - r["lift"]) - r["clean_fpr"]) for r in rows if r["tpr"] is not None and r["lift"] is not None]
    lines.append(f"Identity check (definitional, not independent): max |(TPR - lift) - clean FPR| = {max(gap):.3f}. TPR = per-window alarm rate over the attacked half of each sequence.")
    os.makedirs(OUT)
    open(OUT + "m4_tpr.md", "w").write("\n".join(lines) + "\n")
    json.dump(rows, open(OUT + "m4_tpr.json", "w"), indent=1)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
