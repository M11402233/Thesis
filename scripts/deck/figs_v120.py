# v1.20 簡報用圖（2026-11-29）：只讀既有 D-50PH 腳本輸出（data/results/phase2/d50ph_*），不重算任何結果。
# 輸出：data/results/phase2/d50ph_deck_figs/（新目錄；已存在之檔案拒絕覆寫）。用法：python3 scripts/deck/figs_v120.py
import json, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

R = "data/results/phase2/"
OUT = R + "d50ph_deck_figs/"
os.makedirs(OUT, exist_ok=True)
J = lambda p: json.load(open(R + p))

INK, MUTED, GRID = "#16202E", "#5B6676", "#E3E8EF"
TEAL, AMBER, RED, GREY, NAVY, VIOLET = "#0F8F8A", "#D98E04", "#C62828", "#9AA3AE", "#2F4B7C", "#7A4FA3"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True})

def save(fig, name):
    p = OUT + name
    if os.path.exists(p):
        sys.exit(f"拒絕覆寫 {p}")
    fig.savefig(p, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", p)

SEEDS = [str(s) for s in range(4200, 4208)]

# ---- 圖 1：D-50PH 每 seed 換手事件數；乾淨融合（v1）註記組成 ----
fv = J("d50ph_fusion_v1/summary.json")["seeds"]
fig, ax = plt.subplots(figsize=(5.2, 3.4))
ho = [fv[s]["inputs"]["n_ho"] for s in SEEDS]
ax.bar(range(8), ho, color=NAVY, width=0.6)
for i, v in enumerate(ho):
    ax.text(i, v + 120, f"{v:,}", ha="center", fontsize=8.5, color=INK)
ax.set_xticks(range(8), [s[-2:] for s in SEEDS])
ax.set_xlabel("seed (42xx)"); ax.set_ylabel("paired handover events (300 s)")
ax.set_title("Handovers per run — 50 UEs, FixedTtt", fontsize=11.5, color=INK, loc="left")
ax.set_ylim(0, max(ho) * 1.15)
save(fig, "f1a_handovers.png")

fig, ax = plt.subplots(figsize=(5.2, 3.4))
tr = [fv[s]["decisions"].get("trusted", 0) / fv[s]["n_annotations"] for s in SEEDS]
lt = [fv[s]["decisions"].get("low-trust", 0) / fv[s]["n_annotations"] for s in SEEDS]
ax.bar(range(8), tr, color=TEAL, width=0.6, label="trusted")
ax.bar(range(8), lt, bottom=tr, color=AMBER, width=0.6, label="low-trust (peer check alone)")
for i, v in enumerate(lt):
    ax.text(i, 1.005, f"{v*100:.1f}%", ha="center", va="bottom", fontsize=8.5, color=INK)
ax.set_ylim(0.80, 1.06); ax.set_xticks(range(8), [s[-2:] for s in SEEDS])
ax.set_xlabel("seed (42xx)"); ax.set_ylabel("share of (node, window)")
ax.set_title("Clean data, fusion v1 — rejected 0, abstain 0", fontsize=11.5, color=INK, loc="left")
ax.legend(loc="lower right", fontsize=9, frameon=True)
save(fig, "f1b_clean_fusion.png")

# ---- 圖 2：原始 S_i（M0）之 lift；漂移↑速率掃描（空間 vs 時間參照） ----
c3 = J("d50ph_C3_v1/C3_paired.json")["methods"]
ATT = [("step_x0.6", "×0.6"), ("step_x0.8", "×0.8"), ("step_x0.9", "×0.9"), ("driftDown_0.01", "drift↓\n1 %/s"),
       ("step_x1.2", "×1.2"), ("step_x1.3", "×1.3"), ("step_x1.5", "×1.5"), ("driftUpCap_0.01", "drift↑\n1 %/s")]
m0 = c3["M0_Si_original"]
fig, ax = plt.subplots(figsize=(5.6, 3.4))
for i, (k, lab) in enumerate(ATT):
    v = m0[k]["lift"]; lo, hi = m0[k]["lift_seed_range"]
    ax.bar(i, v, color=(RED if v < 0 else TEAL), width=0.6)
    ax.plot([i, i], [lo, hi], color=INK, lw=1.2)
ax.axhline(0, color=INK, lw=0.9)
ax.axvline(3.5, color=GREY, lw=0.9, ls="--")
ax.text(1.5, 0.125, "lowering (lure)", ha="center", color=MUTED, fontsize=9)
ax.text(5.5, 0.125, "raising", ha="center", color=MUTED, fontsize=9)
ax.set_xticks(range(len(ATT)), [l for _, l in ATT], fontsize=9)
ax.set_ylabel("lift = attack − clean alarm rate"); ax.set_ylim(-0.08, 0.14)
ax.set_title(f"Peer check S_i as frozen (τ_S = 4); clean alarms {m0['clean_alarm_rate']['mean']:.3f}", fontsize=11, color=INK, loc="left")
save(fig, "f2a_si_lift.png")

av = J("d50ph_attacks_v1/summary.json")
rates = [0.1, 0.2, 0.5, 1, 2, 4, 8, 15]
fig, ax = plt.subplots(figsize=(5.0, 3.4))
for key, lab, col, mk in (("spatial_common_lift", "same-second peers (S_i)", TEAL, "o"),
                          ("temporal_common_lift", "own last 10 s", GREY, "s")):
    d = [av[f"Si_drift_up_{r:g}"][key] for r in rates]
    ax.fill_between(rates, [x["seed_min"] for x in d], [x["seed_max"] for x in d], color=col, alpha=0.15, lw=0)
    ax.plot(rates, [x["mean"] for x in d], "-" + mk, color=col, lw=2, ms=6, label=lab)
ax.set_xscale("log"); ax.set_xticks(rates, [f"{r:g}" for r in rates])
ax.set_xlabel("upward drift (% of mean delay per second)"); ax.set_ylabel("lift (seed mean; band = seed range)")
ax.set_title("Upward drift: peer vs self reference", fontsize=11.5, color=INK, loc="left")
ax.legend(fontsize=9, loc="upper left")
save(fig, "f2b_drift_up.png")

# ---- 圖 3：C3 同誤報比較（只列可比方法） ----
comp = J("d50ph_C3_v1/C3_paired.json")["comparable"]
MS = [("M3_peer_lin", "peer (linear)", TEAL), ("M5_peer_log_low", "peer, lower side only", NAVY),
      ("M2_selfref", "self-reference", GREY), ("M7_prior_lstm", "LSTM, prior-work style (raise-trained)", AMBER),
      ("M8_sup_lstm", "supervised, known attack types", VIOLET)]
assert all(comp[m] for m, _, _ in MS), "非可比方法不得進入此圖"
ATT3 = [("step_x0.6", "×0.6"), ("step_x0.8", "×0.8"), ("driftDown_0.01", "drift↓ 1 %/s"),
        ("step_x1.2", "×1.2"), ("step_x1.5", "×1.5"), ("driftUpCap_0.01", "drift↑ 1 %/s")]
fig, ax = plt.subplots(figsize=(7.4, 3.5))
w = 0.15
for j, (m, lab, col) in enumerate(MS):
    for i, (k, _) in enumerate(ATT3):
        x = i + (j - 2) * w
        v = c3[m][k]["lift"]; lo, hi = c3[m][k]["lift_seed_range"]
        ax.bar(x, v, width=w * 0.92, color=col, label=lab if i == 0 else None)
        ax.plot([x, x], [lo, hi], color=INK, lw=0.8)
ax.axhline(0, color=INK, lw=0.9)
ax.set_xticks(range(len(ATT3)), [l for _, l in ATT3])
ax.set_ylabel("lift (seed mean; bar = seed range)")
ax.set_title("Same data, same attacks, clean alarms in the 0.5–2 % band", fontsize=11.5, color=INK, loc="left")
ax.legend(fontsize=8.3, loc="upper right", ncol=1, frameon=True)
save(fig, "f3a_c3_lift.png")

ALLM = [("M0_Si_original", "S_i as frozen"), ("M1_range", "range check"), ("M6_cusum_low", "CUSUM ↓"),
        ("M6_cusum_up", "CUSUM ↑"), ("M2_selfref", "self-ref."), ("M3_peer_lin", "peer lin."),
        ("M4_peer_log2", "peer log"), ("M5_peer_log_low", "peer low-side"), ("M7_prior_lstm", "LSTM prior"),
        ("M8_sup_lstm", "supervised")]
fig, ax = plt.subplots(figsize=(4.2, 3.5))
for i, (m, lab) in enumerate(ALLM):
    v = c3[m]["clean_alarm_rate"]["mean"]; lo, hi = c3[m]["clean_alarm_rate"]["seed_range"]
    ax.barh(i, v * 100, color=(TEAL if comp[m] else GREY), height=0.6)
    ax.plot([lo * 100, hi * 100], [i, i], color=INK, lw=1)
ax.axvspan(0.5, 2.0, color=TEAL, alpha=0.10, lw=0)
ax.set_yticks(range(len(ALLM)), [l for _, l in ALLM], fontsize=9); ax.invert_yaxis()
ax.set_xlabel("clean alarm rate on test seed (%)")
ax.set_title("Comparable band 0.5–2 %", fontsize=11.5, color=INK, loc="left")
save(fig, "f3b_c3_clean.png")

# ---- 圖 4：名單攻擊之連帶損失 v1 vs v2；刪除攻擊之目標挑選 ----
tot = J("d50ph_v2_compare/totals.json")
CASES = [("E5_fab+1_full", "fabricate +1\n(one window)"), ("E7_+1/-0_full", "fabricate +1\n(persistent)"),
         ("E5_del-1_full", "delete 1\n(one window)"), ("E7_+0/-1_full", "delete 1\n(persistent)"),
         ("E5_replace_full", "replace 1\n(one window)")]
fig, ax = plt.subplots(figsize=(5.8, 3.4))
for i, (k, lab) in enumerate(CASES):
    for j, (v, col) in enumerate((("v1", GREY), ("v2", TEAL))):
        d = tot[f"{k}|{v}|now"]
        assert d["att_admit"] == 0
        f = d.get("oth_lost", 0) / d["oth_base"]
        ax.bar(i + (j - 0.5) * 0.36, f * 100, width=0.34, color=col, label=(v if i == 0 else None))
        ax.text(i + (j - 0.5) * 0.36, f * 100 + 2, f"{f*100:.0f}", ha="center", fontsize=8.5, color=INK)
ax.set_xticks(range(len(CASES)), [l for _, l in CASES], fontsize=8.5)
ax.set_ylim(0, 112); ax.set_ylabel("other nodes' clean-admitted\nreports lost (%)")
ax.set_title("List edits by one node, fixed victim script (lowest IMSI)", fontsize=11, color=INK, loc="left")
ax.legend(fontsize=9, loc="center right", bbox_to_anchor=(1.0, 0.62))
save(fig, "f4a_collateral_v1v2.png")

wc = J("d50ph_v2_worstcase/summary.json")
fig, ax = plt.subplots(figsize=(5.0, 3.4))
for strat, lab, col, mk in (("fixed", "fixed script (lowest IMSI)", GREY, "s"),
                             ("causal", "field-wide history (stronger info)", RED, "o"),
                             ("oracle", "with next-second info (reference)", VIOLET, "^")):
    ns = [1, 2, 3, 4]
    ys = [wc[f"persist|{n}|full|{strat}|v2"]["oth_lost_frac"] * 100 for n in ns]
    lo = [wc[f"persist|{n}|full|{strat}|v2"]["seed_min"] * 100 for n in ns]
    hi = [wc[f"persist|{n}|full|{strat}|v2"]["seed_max"] * 100 for n in ns]
    ax.fill_between(ns, lo, hi, color=col, alpha=0.13, lw=0)
    ax.plot(ns, ys, "-" + mk, color=col, lw=2, ms=6, label=lab)
ax.set_xticks([1, 2, 3, 4]); ax.set_xlabel("UEs deleted from the list (persistent)")
ax.set_ylabel("collateral loss under v2 (%)"); ax.set_ylim(0, 75)
ax.set_title("v2: target choice matters (band = seed range)", fontsize=11, color=INK, loc="left")
ax.legend(fontsize=8.5, loc="lower right")
save(fig, "f4b_deletion_targets.png")
