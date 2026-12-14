# v1.31／正文 v13 圖（2026-12-09，外部審稿第 4 點）：驗證器之輸入來源——哪一端產生、哪一端收到、本實驗如何送入。
# 純示意圖（不讀結果）。輸出 data/results/phase2/deck_figs_v131/trust_inputs.png（拒絕覆寫）。在 repo 根目錄執行。
import os, sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
OUT = "data/results/phase2/deck_figs_v131/"
os.makedirs(OUT, exist_ok=True)
INK, MUTED, RED, TEAL, GREY, BG = "#16202E", "#5B6676", "#C8402F", "#0F8F8A", "#8A94A3", "#F4F6F9"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10.5})
def fig1():
    fig, ax = plt.subplots(figsize=(13.0, 6.2)); ax.set_xlim(0, 13); ax.set_ylim(0, 6.2); ax.axis("off")
    
    
    def box(x, y, w, h, title, sub, edge, fill="white", lw=1.6, ls="-"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fill, ec=edge, lw=lw, ls=ls))
        ax.text(x + 0.12, y + h - 0.16, title, ha="left", va="top", fontsize=10.5, weight="bold", color=INK)
        ax.text(x + 0.12, y + h - 0.48, sub, ha="left", va="top", fontsize=8.8, color=MUTED, linespacing=1.35)
    
    
    def arrow(x0, y0, x1, y1, col, ls="-"):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=13, color=col, lw=1.8, ls=ls))
    
    
    ax.text(0.1, 6.05, "PRODUCED BY", fontsize=9, color=MUTED, weight="bold")
    ax.text(4.55, 6.05, "WHAT IT IS  ·  HOW IT REACHES THE VERIFIER", fontsize=9, color=MUTED, weight="bold")
    ax.text(10.35, 6.05, "RECEIVED BY", fontsize=9, color=MUTED, weight="bold")
    rows = [  # (producer title, producer sub, edge, item, path, trust, channel style, colour)
        ("gNB k  ·  E2 KPM assembly point", "node under test (threat scope:\nmay tamper with its KPM reports)", RED,
         "KPM reports: UE list + DL delay per cell", "E2SM-KPM over E2 (exists).  Here: ns-3 traces (UE map,\nper-cell RLC) replayed; attacks injected here only", "verified, not trusted", "-", RED),
        ("LTE anchor eNB (cell 1)  ·  RRC", "trust root by assumption", TEAL,
         "Anchor UE list (RRC connected)", "No E2 report carries it in this setup.  Here: read\ndirectly from the ns-3 trace (R9_enb_uemap, cell 1)", "assumed trusted", "--", TEAL),
        ("Source / target gNB  ·  RRC", "handover procedure endpoints\n(may include gNB k itself)", TEAL,
         "Handover events (start / end)", "Not delivered over E2 in this setup.  Here: ns-3\nEnbHandoverStart/End traces; assumed untampered", "assumed trusted", "--", TEAL),
        ("LTE anchor eNB  ·  RRC", "initial access of each UE", TEAL,
         "Initial attachment (v2.1 only)", "Not provided by E2 today.  Here: a 4 s rerun logs\nthe first 3 s; no later invalidation assumed", "assumed trusted", "--", TEAL),
    ]
    for r, (pt, ps, pe, item, path, trust, ls, col) in enumerate(rows):
        y = 4.75 - r * 1.38; yc = y + 0.54
        box(0.1, y, 3.85, 1.08, pt, ps, pe)
        ax.text(3.83, y + 0.1, trust, fontsize=8.8, color=col, weight="bold", va="bottom", ha="right")
        arrow(3.98, yc, 10.28, yc, col, ls)
        ax.text(4.3, yc + 0.1, item, fontsize=10.2, weight="bold", color=INK, va="bottom")
        ax.text(4.3, yc - 0.1, path, fontsize=8.8, color=MUTED, va="top", linespacing=1.35)
    box(10.3, 0.55, 2.6, 5.3, "C-ZT verifier", "P1 Detection\nP2 Trust Assessment\nP3 Policy Enforcement\n\n(Near-RT RIC xApps;\nhere: offline trace replay)", INK, fill=BG, lw=2)
    ax.plot([4.9, 5.5], [0.12, 0.12], color=RED, lw=1.8); ax.text(5.6, 0.12, "E2 path that exists", va="center", fontsize=8.8, color=INK)
    ax.plot([7.6, 8.2], [0.12, 0.12], color=TEAL, lw=1.8, ls="--"); ax.text(8.3, 0.12, "assumed channel (not in E2 today; read from traces here)", va="center", fontsize=8.8, color=INK)
    fig.savefig(OUT + "trust_inputs.png", dpi=200, bbox_inches="tight", facecolor="white"); print("wrote", OUT + "trust_inputs.png")


if not os.path.exists(OUT + "trust_inputs.png"):
    fig1()
else:
    print("skip existing trust_inputs.png")

# ---------------------------------------------------------------- 圖 2：定位結果（v2、v2.1、E35 簡單定位兩版）＋前提標示
# 只讀 d50ph_v21_compare/summary.json、e35_simple_locate/summary.json、e35_lag1/summary.json；持續刪 1–4 人，只知自身歷史之攻擊者。
import json
R = "data/results/phase2/"
P2 = OUT + "locate_e35.png"
if os.path.exists(P2):
    print('skip existing', P2)   # 圖 2
else:
    R = "data/results/phase2/"
    V = json.load(open(R + "d50ph_v21_compare/summary.json")); B0 = json.load(open(R + "e35_simple_locate/summary.json")); B1 = json.load(open(R + "e35_lag1/summary.json"))
    ns = [1, 2, 3, 4]
    series = [("v2 (events only)", GREY, "s", [V[f"persist|{n}|full|causal_own|v2"] for n in ns]),
              ("v2.1 (+ initial attribution; waits / holds)", "#2a78d6", "o", [V[f"persist|{n}|full|causal_own|v21|dA0"] for n in ns]),
              ("simple rule, events arrive late (lag 1)", "#eb6834", "^", [B1[f"persist|{n}|full|causal_own|blast"] for n in ns]),
              ("simple rule, events arrive same window", TEAL, "D", [B0[f"persist|{n}|full|causal_own|blast"] for n in ns])]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12.4, 4.6))
    for ax in (a1, a2):
        ax.spines[["top", "right"]].set_visible(False); ax.grid(True, color="#E3E8EF"); ax.set_axisbelow(True); ax.set_xticks(ns)
        ax.set_xlabel("UEs deleted from the node's list (persistent)")
    for lab, col, mk, rows in series:
        y1 = [100 * r["oth_lost"] / r["oth_base"] for r in rows]; y2 = [100 * r["att_admit"] / r["att_n"] for r in rows]
        a1.plot(ns, y1, "-" + mk, color=col, lw=2, ms=7, label=lab); a2.plot(ns, y2, "-" + mk, color=col, lw=2, ms=7, label=lab)
        a1.text(1 - 0.12, y1[0], f"{y1[0]:.1f}", ha="right", va="center", fontsize=9, color=INK)
        if y2[0] > 0:
            a2.text(1 - 0.12, y2[0], f"{y2[0]:.1f}", ha="right", va="center", fontsize=9, color=INK)
    a1.set_ylabel("other nodes' clean reports not admitted (%)"); a1.set_ylim(-2, 60); a1.set_xlim(0.55, 4.2)
    a2.set_ylabel("attack windows where the attacker is admitted (%)"); a2.set_ylim(-3, 85); a2.set_xlim(0.55, 4.2)
    a1.set_title("Collateral loss", loc="left", fontsize=11, color=INK); a2.set_title("Attacker escapes", loc="left", fontsize=11, color=INK)
    a2.text(2.5, 3.0, "v2, v2.1, same-window rule: 0 in every window", ha="center", fontsize=9, color=INK)
    a2.legend(fontsize=8.6, loc="upper right", frameon=False)
    fig.text(0.01, -0.06, "Premises (not verified): anchor list, handover events and initial attachment are trusted and are not delivered over E2 today — read from ns-3 traces here.\n"
             "v2.1 assumes events may arrive one window late. Dev. seeds 4200–4207, own-history attacker, post-hoc comparison (E35). Clean data: all four admit the same reports.",
             fontsize=8.8, color=MUTED, va="top")
    fig.tight_layout(); fig.savefig(P2, dpi=200, bbox_inches="tight", facecolor="white"); print("wrote", P2)


# ---------------------------------------------------------------- 圖 3：E36 逐窗計數（只讀 e36_chain_counts/chain_counts.json）
P3 = OUT + "chain_e36.png"
if not os.path.exists(P3):
    T = json.load(open(R + "e36_chain_counts/chain_counts.json"))["total"]
    order = [("step_x0.8", "step ×0.8"), ("step_x0.6", "step ×0.6"), ("drift_1pct", "drift 1 %/s"), ("drift_2pct", "drift 2 %/s")]
    fig, ax = plt.subplots(figsize=(11.5, 4.3))
    ax.spines[["top", "right"]].set_visible(False); ax.grid(True, axis="x", color="#E3E8EF"); ax.set_axisbelow(True)
    steps = [("none_lured", "lured with no check", "#8A94A3"), ("chain_flagged", "attacker's report flagged", "#eb6834"),
             ("chain_excluded", "→ not admitted (C_strict)", "#2a78d6"), ("chain_redirected", "→ decision moved elsewhere", TEAL)]
    h = 0.19
    for gi, (key, lab) in enumerate(order):
        c = T[key]
        for si, (f, sl, col) in enumerate(steps):
            y = gi + (si - 1.5) * h
            ax.barh(y, c[f], height=h * 0.9, color=col, label=sl if gi == 0 else None)
            ax.text(c[f] + 40, y, f"{c[f]:,}", va="center", fontsize=8.8, color=INK)
    ax.set_yticks(range(len(order))); ax.set_yticklabels([l for _, l in order]); ax.invert_yaxis()
    ax.set_xlabel("decision-opportunity windows (8 dev. seeds × 7 attacker cells)")
    ax.legend(fontsize=9, loc="upper right", frameon=False)
    fig.text(0.01, -0.04, "Fusion v2.1, rule D0, same-second decision. Chain checked window by window (E36); lure rates match the RQ3 replay seed by seed (R-8).", fontsize=8.8, color=MUTED, va="top")
    fig.tight_layout(); fig.savefig(P3, dpi=200, bbox_inches="tight", facecolor="white"); print("wrote", P3)
