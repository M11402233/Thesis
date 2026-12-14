"""v1.36 第 68 頁圖：漂移 1 %/秒下各防禦之誘導率（全部窗）與 delay regret，逐 seed 點＋中位數。
數字只取自 data/results/phase2/e34_decision_v1/E34.json；中位數須重現 E34_results.md 之表（斷言）。"""
import json, statistics as st, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
S = json.load(open("data/results/phase2/e34_decision_v1/E34.json"))["by_seed"]
ARMS = [("none", "no check", "#eb6834"), ("D0", "rule D0", "#5B6676"), ("R-down", "R-down\n(primary rule)", "#2a78d6"),
        ("R-two", "R-two", "#1baf7a"), ("TL+", "TL⁺", "#8a4fbf")]
def val(s, arm, f):
    o = s["scen"]["drift_1pct"]["own"]
    if arm == "TL+":
        return st.mean(o[f"TL+_t{t}"][f] for t in range(3))
    return o[arm][f]
def within(s, arm):
    if arm == "none": return True
    if arm == "TL+": return all(s["clean_cost"][f"TL+_t{t}"]["within_caps"] for t in range(3))
    return s["clean_cost"][arm]["within_caps"]
REF = {"none": (43.52, 2.72), "D0": (41.90, 2.72), "R-down": (5.57, 0.26), "R-two": (6.24, 0.27), "TL+": (5.81, 0.57)}
for a, _, _ in ARMS:
    l = st.median(val(s, a, "lure_all") for s in S) * 100; r = st.median(val(s, a, "regret_ms") for s in S)
    assert round(l, 2) == REF[a][0] and round(r, 2) == REF[a][1], (a, l, r)
plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#E3E8EF"})
fig, ax = plt.subplots(1, 2, figsize=(12.4, 4.3))
for A, (f, k, t, log) in zip(ax, (("lure_all", 100, "lure rate, all evaluation windows (%)", False), ("regret_ms", 1, "delay regret when decided (ms, log scale)", True))):
    for i, (a, lab, c) in enumerate(ARMS):
        ys = [val(s, a, f) * k for s in S]; ok = [within(s, a) for s in S]
        xs = [i + (j - 3.5) * 0.06 for j in range(len(ys))]
        A.scatter([x for x, o in zip(xs, ok) if o], [y for y, o in zip(ys, ok) if o], color=c, s=34, zorder=3)
        A.scatter([x for x, o in zip(xs, ok) if not o], [y for y, o in zip(ys, ok) if not o], facecolor="white", edgecolor=c, s=34, lw=1.6, zorder=3)
        m = st.median(ys); A.hlines(m, i - .3, i + .3, color="#16202E", lw=2.2, zorder=4)
        A.text(i + .33, m, f"{m:.1f}" if k == 100 else f"{m:.2f}", va="center", fontsize=11)
    A.set_xticks(range(len(ARMS))); A.set_xticklabels([x[1] for x in ARMS]); A.set_title(t, loc="left", fontsize=12)
    A.set_xlim(-.5, len(ARMS) - .3); A.grid(axis="x", visible=False)
    if log:
        A.set_yscale("log"); A.set_yticks([0.1, 0.2, 0.5, 1, 2, 5]); A.set_yticklabels(["0.1", "0.2", "0.5", "1", "2", "5"]); A.minorticks_off()
fig.text(.01, -.04, "Dots = 8 development seeds (hollow = over a clean limit; for TL⁺, any of its 3 training seeds); bar = median. TL⁺ = mean of 3 training seeds per test seed, fall-backs to D0 included.", fontsize=10.5, color="#444")
fig.tight_layout(); fig.savefig("data/results/phase2/deck_figs_v136/e34_drift_seeds.png", dpi=200, bbox_inches="tight", facecolor="white")
print("ok")
