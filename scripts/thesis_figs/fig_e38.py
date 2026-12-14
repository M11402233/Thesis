"""E38 圖：放寬攻擊者改值範圍（[0.05, 2.5]）後，凍結之 D0／L／R 被利用之程度，與 E33 原範圍（[0.5, 1.5]）並列。
數字只讀腳本輸出：
  寬範圍  data/results/phase2/e38_wide/report.json（E_own_per_seed）
  原範圍  開發：data/results/phase2/e33s2_capability/capability_report.json（drl_exploiter 之 lure，即 E_own）
          新 seed：data/results/phase2/e33s2_newseed/newseed_report.json（main.per_seed.*.E）
  腳本最高（不限範圍，開發，D0）：同 capability_report 之 script|* 逐 seed 取最高
平均值以斷言對照 e38_report.log 與 5.8b 之表。"""
import json, statistics as st, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
P = "data/results/phase2/"
W = json.load(open(P + "e38_wide/report.json"))
C = json.load(open(P + "e33s2_capability/capability_report.json"))["per_seed"]
N = json.load(open(P + "e33s2_newseed/newseed_report.json"))["main"]["per_seed"]
ARMS = [("D0", "D0\n(rule, not updated)"), ("L", "L\n(learned, updated)"), ("R", "R\n(simple rule, updated)")]
wide = {k: {a: {s: v * 100 for s, v in W[k]["arms"][a]["E_own_per_seed"].items()} for a, _ in ARMS} for k in ("dev", "new")}
narrow = {"dev": {a: {s: v["lure"] * 100 for s, v in C[a]["drl_exploiter"].items()} for a, _ in ARMS},
          "new": {a: {s: N[s][a]["E"] * 100 for s in N} for a, _ in ARMS}}
script_d0 = st.mean(max(C["D0"][k][s]["lure"] for k in C["D0"] if k.startswith("script|")) for s in C["D0"]["drl_exploiter"]) * 100
REF_W = {"dev": (83.33, 20.94, 15.68), "new": (81.81, 15.22, 15.60)}
REF_N = {"dev": (22.17, 13.89, 13.65), "new": (20.52, 12.44, 12.87)}
for k in ("dev", "new"):
    for (a, _), rw, rn in zip(ARMS, REF_W[k], REF_N[k]):
        assert round(st.mean(wide[k][a].values()), 2) == rw, (k, a, "wide")
        assert round(st.mean(narrow[k][a].values()), 2) == rn, (k, a, "narrow")
assert round(script_d0, 2) == 50.74, script_d0
plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#E3E8EF"})
CN, CW = "#8C96A3", "#C8432F"
fig, axs = plt.subplots(1, 2, figsize=(12.6, 4.6), sharey=True)
for ax, k, title in zip(axs, ("dev", "new"), ("Development seeds 4200–4207", "New seeds 4208–4215 (read once)")):
    for i, (a, lab) in enumerate(ARMS):
        for off, src, c, name in ((-0.18, narrow, CN, "[0.5, 1.5]  (E33)"), (0.18, wide, CW, "[0.05, 2.5]  (E38)")):
            ys = list(src[k][a].values()); xs = [i + off + (j - 3.5) * 0.025 for j in range(len(ys))]
            ax.scatter(xs, ys, s=22, color=c, alpha=.75, zorder=3, label=name if i == 0 else None)
            m = st.mean(ys); ax.hlines(m, i + off - .13, i + off + .13, color=c, lw=2.6, zorder=4)
            ax.text(i + off, min(ys) - 2, f"{m:.1f}", ha="center", va="top", fontsize=11, color="#16202E", fontweight="bold")
    if k == "dev":
        ax.axhline(script_d0, color="#16202E", lw=1, ls="--", zorder=1)
        ax.text(2.45, script_d0 + 1.5, f"best scripted attack on D0, no range limit: {script_d0:.1f}", ha="right", fontsize=10, color="#16202E")
    ax.set_xticks(range(3)); ax.set_xticklabels([x[1] for x in ARMS]); ax.grid(axis="x", visible=False)
    ax.set_title(title, loc="left", fontsize=12); ax.set_ylim(0, 100); ax.set_xlim(-.5, 2.5)
axs[0].set_ylabel("lure rate vs. own 3 exploiters (%)")
axs[0].legend(title="attacker multiplier range", loc="upper right", fontsize=10.5, title_fontsize=10.5, frameon=False)
fig.text(.01, -.06, "Dots = seeds (new seeds: median of 8 fold models); bar = mean of 8 seeds. Defenders are the frozen E33 stage-2 finals; they were NOT retrained against the\n"
         "wider-range attacker. Attackers observe own history plus the lagged peer median (E33 setting). Lure rate over the attacker's own opportunity windows.", fontsize=10, color="#444")
fig.tight_layout(); out = P + "e38_wide/fig_e38_wide_range.png"
fig.savefig(out, dpi=200, bbox_inches="tight", facecolor="white"); print("ok", out)
