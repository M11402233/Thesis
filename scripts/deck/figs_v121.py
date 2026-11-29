# v1.21 簡報用圖（2026-11-29）：只讀 d50ph_v21_compare/summary.json（防禦規格 §13.10），不重算。
# 輸出 data/results/phase2/d50ph_deck_figs_v121/f4c_v2_vs_v21.png（拒絕覆寫）。用法：python3 scripts/deck/figs_v121.py
import json, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
OUT = "data/results/phase2/d50ph_deck_figs_v121/f4c_v2_vs_v21.png"
if os.path.exists(OUT):
    sys.exit(f"拒絕覆寫 {OUT}")
S = json.load(open("data/results/phase2/d50ph_v21_compare/summary.json"))
INK, MUTED, GRID, TEAL, NAVY, GREY = "#16202E", "#5B6676", "#E3E8EF", "#0F8F8A", "#2F4B7C", "#9AA3AE"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True})
fig, ax = plt.subplots(figsize=(5.0, 3.8))
ns = [1, 2, 3, 4]
for tag, lab, col, mk in (("v2", "v2", GREY, "s"), ("v21|dA0", "v2.1 (initial attribution)", TEAL, "o")):
    k = [S[f"persist|{n}|full|causal_own|{tag}"] for n in ns]
    assert all(x["att_admit"] == 0 for x in k)
    if tag != "v2":
        assert all(S[f"persist|{n}|full|causal_own|v21|dA1"] == S[f"persist|{n}|full|causal_own|v21|dA0"] for n in ns)
    ys = [x["oth_lost"] / x["oth_base"] * 100 for x in k]          # 原始計數，避免二次四捨五入
    ax.fill_between(ns, [x["seed_min"] * 100 for x in k], [x["seed_max"] * 100 for x in k], color=col, alpha=0.15, lw=0)
    ax.plot(ns, ys, "-" + mk, color=col, lw=2, ms=6, label=lab)
    for n, y in zip(ns, ys):
        ax.text(n, y + (3 if tag == "v2" else -6.5), f"{y:.1f}", ha="center", fontsize=8.5, color=INK)
ax.set_xticks(ns); ax.set_xlabel("UEs deleted from the list (persistent)")
ax.set_ylabel("collateral loss (%)"); ax.set_ylim(0, 75)
ax.set_title("Own-history attacker (main case); band = seed range", fontsize=10.5, color=INK, loc="left")
ax.legend(fontsize=8.5, loc="lower right")
fig.savefig(OUT, dpi=200, bbox_inches="tight", facecolor="white"); print("wrote", OUT)
