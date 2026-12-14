# v1.32 圖（2026-12-09）：E35 v2（新 seed）與 E36-L。只讀 e35v2_new/summary.json、e36l_learned_chain/summary.json。拒絕覆寫。在 repo 根目錄執行。
import os, json
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
OUT = "data/results/phase2/deck_figs_v132/"; os.makedirs(OUT, exist_ok=True)
R = "data/results/phase2/"
INK, MUTED, GREY, TEAL, BLUE, ORG = "#16202E", "#5B6676", "#8A94A3", "#0F8F8A", "#2a78d6", "#eb6834"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10.5})
def style(ax):
    ax.spines[["top", "right"]].set_visible(False); ax.grid(True, color="#E3E8EF"); ax.set_axisbelow(True)
P1 = OUT + "locate_e35v2.png"
if not os.path.exists(P1):
    S = json.load(open(R + "e35v2_new/summary.json")); ns = [1, 2, 3, 4]
    ser = [("v2.1 (holds when events may be late)", BLUE, "o", "v21"),
           ("simple rule, waits one window when a UE is missing", TEAL, "D", "blast"),
           ("simple rule, never waits", ORG, "^", "lag1")]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12.4, 4.6))
    for ax in (a1, a2): style(ax); ax.set_xticks(ns); ax.set_xlabel("UEs deleted from the node's list (persistent)")
    for lab, col, mk, k in ser:
        rows = [S[f"persist|{n}|full|causal_own|{k}"] for n in ns]
        y1 = [100 * r["oth_lost_frac"] for r in rows]; y2 = [100 * r["att_admit"] / r["att_n"] for r in rows]
        a1.plot(ns, y1, "-" + mk, color=col, lw=2, ms=7, label=lab); a2.plot(ns, y2, "-" + mk, color=col, lw=2, ms=7, label=lab)
        a1.text(1 - 0.1, y1[0], f"{y1[0]:.1f}", ha="right", va="center", fontsize=9, color=INK)
        if y2[0] > 0: a2.text(1 - 0.1, y2[0], f"{y2[0]:.1f}", ha="right", va="center", fontsize=9, color=INK)
    a1.set_ylabel("other nodes' clean reports not admitted (%)"); a1.set_ylim(-2, 55); a1.set_xlim(0.5, 4.2)
    a2.set_ylabel("attack windows where the attacker is admitted (%)"); a2.set_ylim(-3, 90); a2.set_xlim(0.5, 4.2)
    a1.set_title("Collateral loss", loc="left", fontsize=11, color=INK); a2.set_title("Attacker escapes", loc="left", fontsize=11, color=INK)
    a2.text(2.5, 4.0, "v2.1 and the waiting rule: 0 in every window", ha="center", fontsize=9, color=INK)
    a1.legend(fontsize=8.8, loc="upper left", frameon=False)
    fig.text(0.01, -0.04, "New seeds 4208–4215, own-history attacker (E35 v2). Both v2.1 and the waiting rule publish one window later when a UE is missing (100 % of attack windows; 1.3 % of clean windows).\n"
             "Premise (not measured): handover events arrive at most one window late. Clean data: the three admit the same reports.", fontsize=8.8, color=MUTED, va="top")
    fig.tight_layout(); fig.savefig(P1, dpi=200, bbox_inches="tight", facecolor="white"); print("wrote", P1)
P2 = OUT + "chain_e36l.png"
if not os.path.exists(P2):
    C = json.load(open(R + "e36l_learned_chain/summary.json")); arms = ["D0", "L", "R"]
    def g(ds, a, k="exploit"): return C[f"{ds}|{a}|{k}"]
    fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(13.2, 4.3))
    for ax in (a1, a2, a3): style(ax)
    w = 0.36; xs = range(3)
    for j, (ds, col, nm) in enumerate((("dev", GREY, "dev. seeds"), ("new", BLUE, "new seeds"))):
        v = [100 * g(ds, a)["none_lured"] / g(ds, a)["opp"] for a in arms]
        b = a1.bar([x + (j - .5) * w for x in xs], v, w, color=col, label=nm)
        for r, t in zip(b, v): a1.text(r.get_x() + r.get_width() / 2, t + .4, f"{t:.1f}", ha="center", fontsize=8.8, color=INK)
        v = [100 * g(ds, a)["chain_flagged"] / g(ds, a)["none_lured"] for a in arms]
        b = a2.bar([x + (j - .5) * w for x in xs], v, w, color=col)
        for r, t in zip(b, v): a2.text(r.get_x() + r.get_width() / 2, t + .5, f"{t:.1f}", ha="center", fontsize=8.8, color=INK)
    a1.set_title("A  Windows lured when nothing is checked", loc="left", fontsize=10.5, color=INK); a1.set_ylabel("% of opportunity windows")
    a2.set_title("B  Of those, attacker's report flagged", loc="left", fontsize=10.5, color=INK); a2.set_ylabel("% of the lured windows")
    for ax in (a1, a2): ax.set_xticks(list(xs)); ax.set_xticklabels(arms)
    a1.legend(fontsize=9, frameon=False)
    for j, (k, col, nm) in enumerate(((None, ORG, "under attack"), (None, TEAL, "clean data"))):
        v = [100 * (g("new", a)["opp_flagged"] if j == 0 else g("new", a)["opp_clean_flagged"]) / g("new", a)["opp"] for a in arms]
        b = a3.bar([x + (j - .5) * w for x in xs], v, w, color=col, label=nm)
        for r, t in zip(b, v): a3.text(r.get_x() + r.get_width() / 2, t + .3, f"{t:.1f}", ha="center", fontsize=8.8, color=INK)
    a3.set_xticks(list(xs)); a3.set_xticklabels(arms); a3.legend(fontsize=9, frameon=False)
    a3.set_title("C  Flag rate, new seeds", loc="left", fontsize=10.5, color=INK); a3.set_ylabel("% of opportunity windows")
    fig.text(0.01, -0.03, "Learned exploiters vs the final policy of each arm (E36-L, replay of E33 stage 2). L: attacker lures less but is flagged no more often than on clean data (C) — it backs off. R: both.", fontsize=8.8, color=MUTED, va="top")
    fig.tight_layout(); fig.savefig(P2, dpi=200, bbox_inches="tight", facecolor="white"); print("wrote", P2)
