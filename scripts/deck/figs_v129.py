# v1.29 圖（2026-12-08）：只讀既有輸出，不重算。拒絕覆寫。在 repo 根目錄執行。
# 圖 1：E33 第二階段 L／R／D0 之利用者誘導率 E，四種資料（開發、新 seed、12 UE 零調整、12 UE 重新校準），逐 seed。
# 圖 2：固定對手池下之獎勵敏感度（開發 seed），逐 seed。
import json, os, sys, statistics as st
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
R = "data/results/phase2/"; OUT = R + "deck_figs_v129/"
if os.path.exists(OUT): sys.exit("拒絕覆寫 " + OUT)
INK, MUTED, GRID = "#16202E", "#5B6676", "#E3E8EF"
COL = {"D0": "#5B6676", "L": "#eb6834", "R": "#2a78d6"}; MK = {"D0": "s", "L": "D", "R": "o"}
NAME = {"D0": "D0 (no update)", "L": "L (learned TL⁺)", "R": "R (simple rules)"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "axes.axisbelow": True})
os.makedirs(OUT)
def save(fig, n): fig.savefig(OUT + n, dpi=200, bbox_inches="tight", facecolor="white"); print("wrote", OUT + n)
# 1
P = [("e33s2_final/report.json", "50 UE, dev. seeds\n4200–4207"), ("e33s2_newseed/newseed_report.json", "50 UE, new seeds\n4208–4215"),
     ("e33s2_ds12/report_zero.json", "12 UE, zero-adjust\n(main transfer)"), ("e33s2_ds12/report_recal.json", "12 UE, recalibrated\n(secondary)")]
fig, axs = plt.subplots(1, 4, figsize=(12.4, 4.2), sharey=True); summ = {}
for ax, (f, t) in zip(axs, P):
    m = json.load(open(R + f))["main"]["per_seed"]; S = sorted(m)
    for i, a in enumerate(("D0", "L", "R")):
        for j, s in enumerate(S):
            v = m[s][a]; ok = v["ok"]
            ax.plot([i + (j - 3.5) * .06], [100 * v["E"]], MK[a], color=COL[a], mfc=COL[a] if ok else "white", mew=1.6, ms=7, label=NAME[a] if (j == 0 and f == P[0][0]) else None)
        mean = st.mean(100 * m[s][a]["E"] for s in S); n = sum(m[s][a]["ok"] for s in S); summ[f, a] = (mean, n)
        ax.plot([i - .3, i + .3], [mean] * 2, color=INK, lw=2)
        ax.text(i, 2, f"{n}/8", ha="center", fontsize=11, color=INK)
    ax.set_xticks(range(3)); ax.set_xticklabels(["D0", "L", "R"]); ax.set_title(t, fontsize=11.5, loc="left"); ax.set_ylim(0, 32)
axs[0].set_ylabel("exploiter lure rate E (%)\n(lower = harder to exploit)")
fig.legend(*axs[0].get_legend_handles_labels(), frameon=False, ncol=3, loc="lower left", bbox_to_anchor=(.06, -.07))
fig.suptitle("One marker = one held-out seed; bar = mean of 8; hollow = clean cost above D0 (limit broken); n/8 = seeds within the limit", x=.06, ha="left", fontsize=11.5, y=1.0)
fig.tight_layout(); save(fig, "s1_e33_transfer.png")
for k, v in summ.items(): print(k, round(v[0], 2), v[1])
# 2
s = json.load(open(R + "e33s2_sens/sens_report.json"))
G = [("E33_D0", "D0"), ("E33_R", "R"), ("E33_L", "L\n(6 rounds)"), ("base", "retrain\nβ5 λ.3"), ("b2", "β = 2"), ("b10", "β = 10"), ("l01", "λ = 0.1"), ("l05", "λ = 0.5")]
fig, ax = plt.subplots(figsize=(10.4, 4.0))
for i, (k, t) in enumerate(G):
    c = COL["D0"] if k == "E33_D0" else COL["R"] if k == "E33_R" else COL["L"]; mk = "s" if k == "E33_D0" else "o" if k == "E33_R" else "D"
    per = s[k]["per_seed"]
    for j, sd in enumerate(sorted(per)):
        ax.plot([i + (j - 3.5) * .06], [100 * per[sd]["E"]], mk, color=c, mfc=c if per[sd]["ok"] else "white", mew=1.6, ms=7)
    ax.plot([i - .3, i + .3], [100 * s[k]["mean_E"]] * 2, color=INK, lw=2); ax.text(i, 1, f"{s[k]['ok_seeds']}/8", ha="center", fontsize=11)
ax.axvline(2.5, color=MUTED, lw=1, ls=":"); ax.set_xticks(range(len(G))); ax.set_xticklabels([t for _, t in G]); ax.set_ylim(0, 22)
ax.set_ylabel("lure rate E (%) vs the frozen\nexploiters of L (dev. seeds)")
ax.set_title("Reward weights barely move E; no setting keeps the clean limit on 8/8 seeds (hollow = broken)", loc="left", fontsize=11.5)
save(fig, "s2_reward_sens.png")
