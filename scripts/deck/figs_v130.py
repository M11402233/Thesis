# v1.30 圖（2026-12-08）：只讀既有輸出，不重算。拒絕覆寫。在 repo 根目錄執行。
# 圖 3：攻擊者能力範圍對照（事後分析、開發 seed；data/results/phase2/e33s2_capability/capability_report.json）。
# 每 seed：腳本攻擊（6 種）中誘導率最高者，不限範圍與限制到 DRL 範圍各一；DRL 利用者。誘導率 = 機會窗口徑。
import json, os, sys, statistics as st
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
R = "data/results/phase2/"; OUT = R + "deck_figs_v130/"
if os.path.exists(OUT): sys.exit("拒絕覆寫 " + OUT)
INK, MUTED, GRID = "#16202E", "#5B6676", "#E3E8EF"
COL = {"script": "#8A94A3", "capped": "#2a78d6", "drl": "#eb6834"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "axes.axisbelow": True})
os.makedirs(OUT)
rep = json.load(open(R + "e33s2_capability/capability_report.json"))["per_seed"]
G = [("script", "best scripted\n(unbounded)"), ("capped", "best scripted\n(DRL's bounds)"), ("drl", "DRL exploiter")]
fig, axs = plt.subplots(1, 3, figsize=(12.4, 4.2), sharey=True)
for ax, (arm, title) in zip(axs, [("D0", "D0 (no update)"), ("L", "L (learned TL⁺)"), ("R", "R (simple rules)")]):
    v = rep[arm]; S = sorted(v["drl_exploiter"])
    val = {"script": [100 * max(v[n][s]["lure"] for n in v if n.startswith("script|")) for s in S],
           "capped": [100 * max(v[n][s]["lure"] for n in v if n.startswith("capped|")) for s in S],
           "drl": [100 * v["drl_exploiter"][s]["lure"] for s in S]}
    for i, (g, _) in enumerate(G):
        ax.plot([i + (j - 3.5) * .06 for j in range(8)], val[g], "o", color=COL[g], ms=7)
        m = st.mean(val[g]); ax.plot([i - .3, i + .3], [m] * 2, color=INK, lw=2); ax.text(i + .33, m, f"{m:.1f}", va="center", fontsize=10.5, color=INK)
        print(arm, g, round(m, 2))
    ax.set_xticks(range(3)); ax.set_xticklabels([t for _, t in G], fontsize=10.5); ax.set_title(title, loc="left", fontsize=12)
axs[0].set_ylabel("lure rate on opportunity\nwindows (%)"); axs[0].set_ylim(0, 60)
fig.suptitle("One dot = one dev. seed; bar = mean of 8. Scripted = the highest of six scripted attacks on that seed. DRL's bounds: multiplier 0.5–1.5, change ≤ 0.05 per window",
             x=.06, ha="left", fontsize=10.5, y=1.0)
fig.tight_layout(); fig.savefig(OUT + "s3_attacker_bounds.png", dpi=200, bbox_inches="tight", facecolor="white"); print("wrote", OUT + "s3_attacker_bounds.png")
