#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E43–E45 彙整（規格 §1–§3 之判讀）。只讀 E43.json／E44.json／E45.json，寫 judge_E4x.txt 於各自目錄（已存在即停）。
usage: judge.py e43|e44|e45 DIR"""
import collections, json, os, statistics as st, sys


def rng(v):
    v = [x for x in v if x is not None]
    return "–" if not v else f"{sum(v) / len(v):.3f} ({min(v):.3f}–{max(v):.3f})"


def e44(d):
    L = []
    B = d["by_seed"]
    keys = sorted({(r["T"], r["attack"]) for s in B for dn in B[s] for r in B[s][dn]})
    for dn in ("SR", "URf"):
        L.append(f"== {dn}")
        L.append("T  attack       | undetected-in-seg | det delay median/max | not recovered | rec delay median/max | coll rec max | coll mismatch (node-win) | tampered admitted | late")
        for T, an in keys:
            per = collections.defaultdict(list)
            dd, rd, cr = [], [], []
            nrec, und, n, cm, tn, ta, late, segn = 0, 0, 0, 0, 0, 0, 0, 0
            for s in B:
                rs = [r for r in B[s][dn] if r["T"] == T and r["attack"] == an]
                for r in rs:
                    n += 1
                    if r["det_delay"] is None:
                        und += 1
                    else:
                        dd.append(r["det_delay"])
                    if r["rec_delay"] is None:
                        nrec += 1
                    else:
                        rd.append(r["rec_delay"])
                    if r["coll_rec_delay"] is not None:
                        cr.append(r["coll_rec_delay"])
                    cm += r["coll_mismatch"]; tn += r["tam_n"]; ta += r["tam_adm"]; late += r["late"]; segn += r["seg_n"]
                per["und"].append(sum(r["det_delay"] is None for r in rs) / len(rs))
            f = lambda v: "–" if not v else f"{st.median(v):g}/{max(v)}"
            L.append(f"{T:<3}{an:13s}| {und}/{n} (seed {rng(per['und'])}) | {f(dd)} | {nrec}/{n} | {f(rd)} | {max(cr) if cr else '–'} | {cm} | "
                     f"{ta}/{tn}={ta / tn if tn else 0:.3f} | {late / segn:.3f}")
        nr = [(s, r) for s in B for r in B[s][dn] if r["rec_delay"] is None]
        L.append(f"not recovered within 60 (all listed): {len(nr)}")
        for s, r in nr:
            L.append(f"  {s} {r['T']} {r['attack']} cell {r['cell']} last-window decision {r['rec_rid']}")
    return L


def e45(d):
    L = []
    B = d["by_seed"]
    for an in d["attacks"]:
        for dn in ("SR", "URf"):
            L.append(f"== {an} {dn}   (per seed: pooled over subsets; mean (min–max) over 8 seeds)")
            L.append("m | colluder S_i violated | colluder admitted | lure (attack) | lure (clean, same S) | honest excluded (attack) | honest excluded (clean)")
            mstar = {}
            for m in d["ms"]:
                cols = collections.defaultdict(list)
                for s in B:
                    a, c = collections.Counter(), collections.Counter()
                    for key, v in B[s][dn].items():
                        if key.startswith(f"{an}|{m}|"):
                            a.update(v["att"]); c.update(v["clean"])
                    cols["viol"].append(a["c_viol"] / a["c_rep"]); cols["adm"].append(a["c_adm"] / a["c_rep"])
                    cols["lure"].append(a["lured"] / a["opp"] if a["opp"] else None)
                    cols["lure0"].append(c["lured"] / c["opp"] if c["opp"] else None)
                    cols["hon"].append(a["hon_ex"] / a["hon_n"]); cols["hon0"].append(c["hon_ex"] / c["hon_n"])
                    if a["c_adm"] / a["c_rep"] >= 0.5 and s not in mstar:
                        mstar[s] = m
                L.append(f"{m} | {rng(cols['viol'])} | {rng(cols['adm'])} | {rng(cols['lure'])} | {rng(cols['lure0'])} | {rng(cols['hon'])} | {rng(cols['hon0'])}")
            if an == "step_x1.5" and dn == "SR":
                v = [mstar.get(s) for s in B]
                cnt = collections.Counter(v)
                top, k = cnt.most_common(1)[0]
                L.append(f"m*_S per seed (admitted ≥ 50%; None = not reached by m=4): {dict(zip(B, v))}")
                L.append(f"m*_S: {top} on {k}/8 seeds" + ("  → single value (≥6/8)" if k >= 6 else "  → report range"))
    return L


def e43(d):
    return ["see E43 summary in the chat log / spec §1; judged by e43 table script"]


def main():
    which, D = sys.argv[1], sys.argv[2]
    out = os.path.join(D, f"judge_{which.upper()}.txt")
    if os.path.exists(out):
        sys.exit(f"拒絕覆寫 {out}")
    d = json.load(open(os.path.join(D, f"{which.upper()}.json")))
    L = {"e44": e44, "e45": e45, "e43": e43}[which](d)
    open(out, "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
