# 2026-12-13 (deck v1.38): same as figs_paired_v21.py, caption changed because the figure replaces the band figure on p.57; data/asserts unchanged.
# 2026-12-11: paired-difference figure for the v2 vs v2.1 collateral loss (deck v1.36 p.57; paper Fig. 5 support).
# Reads data/results/phase2/d50ph_v21_compare/v21.json (per seed x attacker cell), recomputes each seed's pooled
# collateral loss, and asserts that min/max/pooled equal summary.json before plotting. Never recomputes the simulation.
# Output: data/results/phase2/d50ph_deck_figs_paired/ (refuses to overwrite).
import json, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

R = "data/results/phase2/d50ph_v21_compare/"
OUTD = "data/results/phase2/deck_figs_v138/"
OUT_PNG, OUT_JSON = OUTD + "paired_v2_v21.png", OUTD + "paired_v2_v21.json"
for p in (OUT_PNG, OUT_JSON):
    if os.path.exists(p):
        sys.exit(f"refusing to overwrite {p}")
os.makedirs(OUTD, exist_ok=True)

V = json.load(open(R + "v21.json"))["results"]
S = json.load(open(R + "summary.json"))
NS = [1, 2, 3, 4]
TAGS = {"v2": "v2", "v21": "v21|dA0"}
res = {}
for n in NS:
    res[n] = {}
    for short, tag in TAGS.items():
        k = f"persist|{n}|full|causal_own|{tag}"
        per = {s: sum(c[k]["oth_lost"] for c in cells.values()) / sum(c[k]["oth_base"] for c in cells.values())
               for s, cells in V.items()}
        pooled = sum(c[k]["oth_lost"] for cells in V.values() for c in cells.values()) / \
                 sum(c[k]["oth_base"] for cells in V.values() for c in cells.values())
        # check: identical to the stored summary used by the deck figure
        assert round(min(per.values()), 4) == S[k]["seed_min"] and round(max(per.values()), 4) == S[k]["seed_max"], (k, "range")
        assert abs(pooled - S[k]["oth_lost"] / S[k]["oth_base"]) < 1e-12, (k, "pooled")
        res[n][short] = {"per_seed": per, "pooled": pooled}
    res[n]["diff_pp"] = {s: 100 * (res[n]["v2"]["per_seed"][s] - res[n]["v21"]["per_seed"][s]) for s in V}
    res[n]["v21_lower_seeds"] = sum(d > 0 for d in res[n]["diff_pp"].values())
json.dump(res, open(OUT_JSON, "w"), indent=1)

INK, MUTED, GRID, TEAL, GREY = "#16202E", "#5B6676", "#E3E8EF", "#0F8F8A", "#9AA3AE"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True})
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.2, 3.9), gridspec_kw={"width_ratios": [1, 1.25]})
seeds = sorted(V)

# left: each seed's v2 -> v2.1 at 1 deleted UE (slope lines)
for s in seeds:
    y0, y1 = 100 * res[1]["v2"]["per_seed"][s], 100 * res[1]["v21"]["per_seed"][s]
    a1.plot([0, 1], [y0, y1], "-", color=MUTED, lw=1.2, alpha=.8)
    a1.plot([0], [y0], "s", color=GREY, ms=8, mec="white", mew=1.5)
    a1.plot([1], [y1], "o", color=TEAL, ms=8, mec="white", mew=1.5)
a1.set_xticks([0, 1], ["v2", "v2.1"]); a1.set_xlim(-0.25, 1.25); a1.set_ylim(0, 50)
a1.set_ylabel("collateral loss (%)"); a1.grid(axis="x", visible=False)
a1.set_title("1 UE deleted: each line = one seed", loc="left", fontsize=11, color=INK)

# right: paired difference per seed, every deletion count
for i, n in enumerate(NS):
    d = [res[n]["diff_pp"][s] for s in seeds]
    xs = [i + (j - 3.5) * 0.05 for j in range(len(d))]
    a2.scatter(xs, d, s=34, color=TEAL, edgecolor="white", linewidth=1.2, zorder=3)
    a2.text(i, max(d) + 1.2, f"{res[n]['v21_lower_seeds']}/8 > 0", ha="center", fontsize=9.5, color=INK)
a2.axhline(0, color=INK, lw=1)
a2.set_xticks(range(4), [str(n) for n in NS]); a2.set_xlabel("UEs deleted from the list (persistent)")
a2.set_ylabel("v2 − v2.1 (percentage points)"); a2.set_ylim(-2, 24); a2.grid(axis="x", visible=False)
a2.set_title("Paired difference per seed (above 0 = v2.1 lower)", loc="left", fontsize=11, color=INK)

fig.text(.01, -.04, "Own-history deleting attacker, development seeds 4200–4207 (own-history case 36.2 % → 24.5 % pooled, 1 UE deleted). "
         "Per-seed values pooled over the six attacker cells.", fontsize=9, color="#444")
fig.tight_layout()
fig.savefig(OUT_PNG, dpi=200, bbox_inches="tight", facecolor="white")
print("wrote", OUT_PNG, OUT_JSON)
for n in NS:
    d = res[n]["diff_pp"].values()
    print(n, f"v2.1 lower {res[n]['v21_lower_seeds']}/8, diff {min(d):.1f}–{max(d):.1f} pp")
