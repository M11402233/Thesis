"""Render the journal-draft figures from the existing figure scripts, with internal codes renamed.

Each source script is run unchanged via runpy; Figure.savefig is patched so that
(1) every text/tick label is rewritten with the paper's names, and
(2) the file is written ONLY to paper/ojcoms_draft_v1/figs/ (never to data/results).
Numbers are whatever the source scripts compute from the result files (they keep their own asserts).
Usage: python3 scripts/paper_figs/render_paper_figs.py
"""
import os, re, runpy, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.figure as mfig
import matplotlib.ticker as mtick
import matplotlib.pyplot as plt

OUT = "paper/ojcoms_draft_v1/figs/"
os.makedirs(OUT, exist_ok=True)

# source script -> {source png basename: paper file name}; other figures from the same script are discarded
JOBS = [
    ("scripts/deck/figs_v120.py", {"f2b_drift_up.png": "fig_peer_vs_self.png"}),
    ("scripts/deck/figs_v132.py", {"locate_e35v2.png": "fig_localization.png", "chain_e36l.png": "fig_chain.png"}),
    ("data/results/phase2/e34_decision_v1/fig_step.py", {"e34_step_v2.png": "fig_decision.png"}),
    ("scripts/deck/figs_v129.py", {"s1_e33_transfer.png": "fig_adaptive.png"}),
    ("scripts/thesis_figs/fig_e38.py", {"fig_e38_wide_range.png": "fig_range.png"}),
]

# exact replacements for whole strings (tick labels, short legend entries)
EXACT = {
    "D0": "SR", "L": "LP", "R": "UR", "rule D0": "SR", "TL⁺": "LP",
    "R-two": "two-sided", "R-down": "UR",
    "R-two (not the primary rule)": "two-sided rule (secondary)", "R-down (primary rule)": "UR (updated rule)",
    "D0 (no update)": "SR (not updated)", "L (learned TL⁺)": "LP (learned policy)", "R (simple rules)": "UR (updated rule)",
    "D0\n(rule, not updated)": "SR\n(not updated)", "L\n(learned, updated)": "LP\n(learned, updated)",
    "R\n(simple rule, updated)": "UR\n(rule, updated)",
    "50 UE, dev. seeds\n4200–4207": "50 UEs, development seeds", "50 UE, new seeds\n4208–4215": "50 UEs, held-out seeds",
    "12 UE, zero-adjust\n(main transfer)": "12 UEs, zero-adjustment\n(main transfer)", "12 UE, recalibrated\n(secondary)": "12 UEs, recalibrated\n(secondary)",
    "dev. seeds": "development seeds", "new seeds": "held-out seeds",
    "Development seeds 4200–4207": "Development seeds", "New seeds 4208–4215 (read once)": "Held-out seeds",
    "C  Flag rate, new seeds": "C  Flag rate, held-out seeds",
    "v2.1 (holds when events may be late)": "EAL (holds when events may be late)",
    "simple rule, waits one window when a UE is missing": "last-record rule, waits one window",
    "simple rule, never waits": "last-record rule, never waits",
    "v2.1 and the waiting rule: 0 in every window": "EAL and the waiting rule: 0 in every window",
    "same-second peers (S_i)": "same-second peers (S)",
    "TL⁺: 6/8 for each train seed": "LP: 6/8 per training seed",
    "[0.5, 1.5]  (E33)": "[0.5, 1.5]  (original range)", "[0.05, 2.5]  (E38)": "[0.05, 2.5]  (extended range)",
    "dev. seeds within both\nclean limits": "development seeds within\nboth clean-cost limits",
}
LEGEND = {"rule D0": "SR (static rule)", "TL⁺": "LP (learned policy)"}  # longer names only inside legends
# substring replacements for long notes / titles (applied in order)
SUBS = [
    ("New seeds 4208–4215, own-history attacker (E35 v2). ", "Held-out seeds, attacker that knows only its own history. "),
    ("Both v2.1 and", "Both EAL and"),
    ("Learned exploiters vs the final policy of each arm (E36-L, replay of E33 stage 2). L: attacker lures less but is flagged no more often than on clean data (C) — it backs off. R: both.",
     "Replay of each defense's final evaluation with the generated attack sequences held fixed. (A) uses the replay with all reports admitted."),
    ("A  Windows lured when nothing is checked", "A  Lured if all reports were admitted"),
    ("DEVELOPMENT RESULTS (seeds 4200–4207, post-hoc design). Medians include seeds over the clean limits; TL⁺ includes fall-backs to D0.",
     "Development seeds. Medians include seeds over the clean-cost limits; LP includes fall-backs to SR."),
    ("One marker = one held-out seed;", "One marker = one seed (held-out: median of 8 fold models);"),
    ("hollow = clean cost above D0 (limit broken)", "hollow = clean cost above SR (limit broken)"),
    ("Defenders are the frozen E33 stage-2 finals; they were NOT retrained against the\n", "Defenses are the frozen finals of the adaptive-attacker evaluation; they were NOT retrained against the\n"),
    ("Attackers observe own history plus the lagged peer median (E33 setting). ", "Attackers observe their own history plus the previous-window peer median. "),
    ("best scripted attack on D0, no range limit", "best scripted attack on SR, no range limit"),
]


def rename(s):
    if s in EXACT:
        return EXACT[s]
    for a, b in SUBS:
        s = s.replace(a, b)
    return s


_orig_savefig = mfig.Figure.savefig
_current = {}


def patched_savefig(self, fname, *a, **k):
    base = os.path.basename(str(fname))
    if base not in _current:
        return None  # discard figures not used in the paper (and never write to the source path)
    for ax in self.axes:
        for axis in (ax.xaxis, ax.yaxis):
            f = axis.get_major_formatter()
            if isinstance(f, mtick.FixedFormatter):
                f.seq = [rename(x) for x in f.seq]
            elif isinstance(f, mtick.FuncFormatter):  # matplotlib >= 3.5 wraps fixed tick labels in a FuncFormatter
                axis.set_major_formatter(mtick.FuncFormatter(lambda x, pos, _f=f: rename(_f(x, pos))))
        leg = ax.get_legend()
        if leg:
            for t in leg.get_texts():
                t.set_text(LEGEND.get(t.get_text(), rename(t.get_text())))
    for leg in self.legends:  # figure-level legends
        for t in leg.get_texts():
            t.set_text(LEGEND.get(t.get_text(), rename(t.get_text())))
    for t in self.findobj(matplotlib.text.Text):
        t.set_text(rename(t.get_text()))
    out = OUT + _current[base]
    k["dpi"] = 300
    _orig_savefig(self, out, *a, **k)
    print("wrote", out)


mfig.Figure.savefig = patched_savefig
plt.savefig = lambda fname, *a, **k: plt.gcf().savefig(fname, *a, **k)
_real_makedirs = os.makedirs
os.makedirs = lambda p, exist_ok=False, **k: None if os.path.isdir(p) else (_ for _ in ()).throw(RuntimeError("source script tried to create " + p))

_real_exists = os.path.exists
for script, names in JOBS:
    _current.clear(); _current.update(names)
    # figs_v120/v129 refuse to run if their own outputs exist; our savefig never writes there, so report them as absent
    os.path.exists = lambda p: False if "deck_figs" in str(p) else _real_exists(p)
    runpy.run_path(script, run_name="__main__")
    os.path.exists = _real_exists
    plt.close("all")
missing = [n for _, d in JOBS for n in d.values() if not os.path.exists(OUT + n)]
assert not missing, missing
print("ok")
