# v1.26 簡報草圖（2026-12-03）：只讀既有輸出，不重算。開發 seed 4200–4207。拒絕覆寫。
import json, os, sys, statistics as st
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
R = "data/results/phase2/"; OUT = R + "deck_figs_v126/"
if os.path.exists(OUT): sys.exit("拒絕覆寫 " + OUT)
INK, MUTED, GRID = "#16202E", "#5B6676", "#E3E8EF"
COL = {"D0": "#5B6676", "TL⁺": "#eb6834", "R-down": "#2a78d6", "R-two": "#1baf7a"}; MK = {"D0": "s", "TL⁺": "D", "R-down": "o", "R-two": "^"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "axes.axisbelow": True})
q = json.load(open(R + "d50ph_RQ3_v3_common/RQ3_common.json")) if os.path.exists(R + "d50ph_RQ3_v3_common/RQ3_common.json") else json.load(open(sys.argv[1]))
a = json.load(open(R + "e31_defender_pair_v1/report.json"))["rows"]; b = json.load(open(R + "e32_rule_baseline_v1/out/report.json"))["rows"]
SE = [str(s) for s in range(4200, 4208)]
def val(det, sc, s, f):
    if det == "TL⁺": return st.mean(r[f] for r in a if r["arm"] == "C-TLp" and r["rule"] == "selected" and r["scen"] == sc and r["held"] == s)
    r = [r["mean"] for r in b if r["name"] == "main|" + ("R-down" if det == "D0" else det) and r["scen"] == sc and r["held"] == s]
    assert len(r) == 1; return r[0][f + "_D0" if det == "D0" else f]
os.makedirs(OUT)
def save(fig, n): fig.savefig(OUT + n, dpi=200, bbox_inches="tight", facecolor="white"); print("wrote", OUT + n)
# 1：D0 之誘導率
keys = sorted(q["by_seed"][SE[0]]); names = [k for k in keys if k.startswith("v21|") and q["by_seed"][SE[0]][k]["same"]["same_second|C_none"]["lured"] is not None]; print(names)
lab = lambda n: n.split("|")[1]; names.sort(key=lambda n: st.median(q["by_seed"][s][n]["same"]["same_second|C_none"]["lured"] for s in SE))
fig, ax = plt.subplots(figsize=(7.2, 3.9))
for j, (p, l, c, m) in enumerate((("C_none", "no check", "#eb6834", "D"), ("C_strict", "rule D0, trusted only", "#2a78d6", "o"))):
    for i, n in enumerate(names):
        v = [100 * q["by_seed"][s][n]["same"]["same_second|" + p]["lured"] for s in SE]; x = i + (-.12 if j == 0 else .12)
        ax.plot([x, x], [min(v), max(v)], color=c, lw=2); ax.plot([x], [st.median(v)], m, color=c, ms=9, label=l if i == 0 else None)
ax.set_xticks(range(len(names))); ax.set_xticklabels(["step ×0.8", "step ×0.6", "drift 1 %/s", "drift 2 %/s"]); ax.set_ylabel("lure rate (%)"); ax.set_ylim(0, 85); ax.legend(frameon=False, loc="upper left")
ax.set_title("Rule D0 barely lowers the lure rate (median, range over 8 dev. seeds)", loc="left", fontsize=11.5); save(fig, "r1_D0_lure.png")
# 2：漂移之多標記，逐 seed
fig, ax = plt.subplots(figsize=(7.2, 3.9))
for d, dx in (("TL⁺", -.2), ("R-down", 0), ("R-two", .2)):
    for i, s in enumerate(SE):
        n = [r for r in a if r["arm"] == "C-TLp" and r["rule"] == "selected" and r["scen"] == "drift" and r["held"] == s]
        ok = (st.mean(r["clean_nontrust"] for r in n) <= 0 and st.mean(r["clean_rej"] for r in n) <= 0) if d == "TL⁺" else (val(d, "drift", s, "clean_nontrust") <= 0 and val(d, "drift", s, "clean_rej") <= 0)
        ax.plot([i + dx], [val(d, "drift", s, "tam_nontrust")], MK[d], color=COL[d], mfc=COL[d] if ok else "white", mew=2, ms=9, label=d if i == 1 else None)
ax.axhline(0, color=MUTED, lw=1); ax.set_xticks(range(8)); ax.set_xticklabels(SE); ax.set_ylabel("extra falsified reports\nflagged vs D0 (per 1,000)"); ax.set_ylim(-40, 760); ax.legend(frameon=False, ncol=3, loc="lower left", bbox_to_anchor=(0, .04))
ax.set_title("Downward drift, per dev. seed — hollow = exceeds a clean limit", loc="left", fontsize=11.5); save(fig, "r2_drift_flags.png")
# 3：決策損失，逐 seed 對 D0 之差（四格；對稱軸）
fig, axs = plt.subplots(1, 4, figsize=(11.6, 3.6))
for ax, (sc, t) in zip(axs, (("clean", "no attack"), ("step0.8", "step ×0.8"), ("step0.6", "step ×0.6"), ("drift", "drift 1 %/s"))):
    for i, d in enumerate(("TL⁺", "R-down", "R-two")):
        for s in SE:
            v = val(d, sc, s, "post_regret") - val("D0", sc, s, "post_regret"); ax.plot([i + (int(s) - 4203.5) * .05], [v], MK[d], color=COL[d], ms=7, mec="white", mew=.8)
        ax.plot([i - .28, i + .28], [st.median(val(d, sc, s, "post_regret") - val("D0", sc, s, "post_regret") for s in SE)] * 2, color=INK, lw=2)
    ax.axhline(0, color=MUTED, lw=1); ax.set_xticks(range(3)); ax.set_xticklabels(["TL⁺", "R-down", "R-two"]); ax.set_title(t, fontsize=11.5, loc="left")
    ax.set_ylim(*((-1.6, .1) if sc == "drift" else (-.15, .7)))
axs[0].set_ylabel("relative regret minus D0\n(below 0 = better)"); fig.suptitle("One dot = one dev. seed, bar = median. Note the drift panel uses its own scale", x=.07, ha="left", fontsize=11.5, y=1.02); fig.tight_layout(); save(fig, "r3_regret_vs_D0.png")
