#!/usr/bin/env python3
"""fig_candidates.py — 重建候選之「多擋 × 多抓」散點（讀 candidates.json；E30_candidate_rebuild_spec.md §4）。usage: fig_candidates.py IN.json OUT.png"""
import json, sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

rows = json.load(open(sys.argv[1]))["rows"]
U = {}
for r in rows:                                               # v1.5 t0 第 1 輪與 v1.4 t0 第 1 輪為同一批存檔
    U.setdefault(("v14t0" if (r["run"] == "v15t0" and r["round"] == 1) else r["run"], r["round"], r["fold"], r["step"]), []).append(r)
X, Y = "extra_blocked_per1000_clean", "extra_flag_per1000_tampered"
d0 = [v[0]["D0"] for v in U.values()]
slope = sum((1 - d["tam_nontrust"]) / (1 - d["clean_nontrust"]) for d in d0) / len(d0)
pure = lambda v: len(v[0]["by_opponent"]) == 1
fig, ax = plt.subplots(1, 2, figsize=(12, 5.2), facecolor="#fcfcfb")
for a, (xl, yl, title) in zip(ax, [((-60, 1000), (-40, 1020), "All 288 candidates"), ((-45, 105), (-22, 110), "Zoom: near the cap (x = 0)")]):
    a.set_facecolor("#fcfcfb")
    for flag, color, marker, label in [(True, "#2a78d6", "o", "trained vs drift attack only"), (False, "#eb6834", "s", "trained vs drift + learned attacker (old rule, rounds 2-3)")]:
        s = [v[0] for v in U.values() if pure(v) == flag]
        a.scatter([r[X] for r in s], [r[Y] for r in s], s=30, c=color, marker=marker, alpha=.8, linewidths=0, label=f"{label} (n={len(s)})")
    a.plot([0, 1000], [0, 1000 * slope], color="#52514e", lw=1, ls="--", label="random extra blocking (no discrimination)")
    a.axvline(0, color="#52514e", lw=1); a.axhline(0, color="#c9c8c2", lw=.8)
    a.set_xlim(*xl); a.set_ylim(*yl); a.set_title(title, fontsize=11)
    a.set_xlabel("Extra clean reports blocked per 1,000 (vs rules)"); a.grid(color="#e8e7e2", lw=.6); a.set_axisbelow(True)
    a.spines[["top", "right"]].set_visible(False)
ax[0].set_ylabel("Extra tampered reports flagged per 1,000 (vs rules)")
near = sorted([v[0] for v in U.values() if v[0]["run"] and any(abs(v[0][X] - t) < .06 for t in (3.6, 6.3, 10.3)) and v[0]["round"] == 1], key=lambda r: r[X])
for r in near:
    ax[1].annotate(f"{r[X]:+.1f} / {r[Y]:+.1f}", (r[X], r[Y]), textcoords="offset points", xytext={3.6: (-62, 34), 6.3: (10, -22), 10.3: (22, 18)}[round(r[X], 1)], fontsize=8, color="#0b0b0b",
                   arrowprops=dict(arrowstyle="-", color="#898781", lw=.6))
assert len(near) == 3, near
fig.legend(*ax[0].get_legend_handles_labels(), loc="lower center", ncol=3, frameon=False, fontsize=9)
fig.suptitle("Rebuilt detector candidates, training seeds only (post-hoc diagnostic)", fontsize=12)
fig.tight_layout(rect=(0, .07, 1, .95)); fig.savefig(sys.argv[2], dpi=160)
print("random slope", round(slope, 3))
