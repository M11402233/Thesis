#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E42 判讀（規格 docs/thesis/E42_anchor_free_spec.md v0 §5）。只讀 E42.json，寫 judge_E42.txt。
合併比率 = 8 seed 計數加總後相除；另列逐 seed 最小–最大。C1 與 A 逐 seed 逐情境逐政策計數比對。"""
import json, os, sys

KEYS = ("win", "node_n", "node_ex", "atk_n", "atk_adm", "tam_n", "tam_adm", "opp", "lured", "avail", "late")
POL = ("S0_none", "S1_id_last", "S2_peer")
MET = {"tam": ("tam_adm", "tam_n"), "excl": ("node_ex", "node_n"), "lure": ("lured", "opp")}


def pct(x):
    return "   –  " if x is None else f"{100 * x:6.1f}"


def main():
    d = json.load(open(sys.argv[1]))
    out = os.path.join(os.path.dirname(sys.argv[1]), "judge_E42.txt")
    S, B = d["seeds"], d["by_seed"]
    scen = list(B[S[0]]["A"].keys())
    L = [f"E42 判讀（{d['spec']}；held-out {S[0]}–{S[-1]}，{len(S)} seed；合併比率，括號 = 逐 seed 最小–最大）", ""]
    L.append("== K0 輸入：錨點名單 == 已登記集合 P 之窗數 ==")
    for k, v in d["k0"].items():
        L.append(f"  {k}: {v['anchor_eq_P']}/{v['windows']}（聯集 == P {v['union_eq_P']}）")
    diff = []
    for s in S:
        for n in scen:
            for p in POL:
                a, c = B[s]["A"][n][p]["counts"], B[s]["C1"][n][p]["counts"]
                for key in KEYS:
                    if a.get(key, 0) != c.get(key, 0):
                        diff.append(f"{s} {n} {p}.{key}: A {a.get(key, 0)} vs C1 {c.get(key, 0)}")
    L += ["", f"== C1 vs A 計數比對：{'完全相同' if not diff else f'{len(diff)} 項不同'} =="] + ["  " + x for x in diff[:40]]
    for m, (num, den) in MET.items():
        L += ["", f"== {m}（{num}/{den}）==", f"{'情境':<12}" + "".join(f"{v + ' ' + p.split('_')[0]:>26}" for v in ("A", "C1", "C2") for p in ("S1_id_last", "S2_peer"))]
        for n in scen:
            row = f"{n:<12}"
            for v in ("A", "C1", "C2"):
                for p in ("S1_id_last", "S2_peer"):
                    cs = [B[s][v][n][p]["counts"] for s in S]
                    N_ = sum(c.get(num, 0) for c in cs); D_ = sum(c.get(den, 0) for c in cs)
                    per = [c.get(num, 0) / c[den] for c in cs if c.get(den)]
                    tot = N_ / D_ if D_ else None
                    rng = f"({pct(min(per)).strip()}–{pct(max(per)).strip()})" if per else ""
                    row += f"{pct(tot)} {rng:>18} "
            L.append(row)
    L += ["", "== C2 vs A：S1 tampered_admitted 逐 seed（C2 > A 之 seed 數）=="]
    for n in scen:
        if n == "clean":
            continue
        gt = 0
        for s in S:
            a, c = B[s]["A"][n]["S1_id_last"]["counts"], B[s]["C2"][n]["S1_id_last"]["counts"]
            if c.get("tam_n") and a.get("tam_n") and c["tam_adm"] / c["tam_n"] > a["tam_adm"] / a["tam_n"]:
                gt += 1
        L.append(f"  {n:<12} {gt}/{len(S)}")
    open(out, "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
