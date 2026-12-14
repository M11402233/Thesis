#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""report_RQ3_d50ph.py — 由 RQ3_d50ph.json 與 delay_audit.json 產生結果文件之數字段（不重算判定）。
usage: report_RQ3_d50ph.py RESULT_DIR OUT.md"""
import json, os, statistics as st, sys

D, OUT = sys.argv[1], sys.argv[2]
if os.path.exists(OUT):
    sys.exit("拒絕覆寫 " + OUT)
r = json.load(open(os.path.join(D, "RQ3_d50ph.json")))
au = json.load(open(os.path.join(D, "delay_audit.json")))["summary"]
S, seeds = r["by_seed"], r["development_seeds"]
ATK = [("clean", "乾淨"), ("step_x0.8", "階躍 ×0.8"), ("step_x0.6", "階躍 ×0.6"), ("drift_1pct", "漂移 1 %/秒"), ("drift_2pct", "漂移 2 %/秒")]
POL = ["C_none", "C_strict", "C_restrict_annot", "C_notrej"]
L = []


def vals(v, atk, book, pol, m):
    return [S[s][f"{v}|{atk}"][f"{book}|{pol}"][m] for s in seeds]


def mr(x, scale=1.0, d=1):
    x = [v for v in x if v is not None]
    return "—" if not x else f"{st.median(x)*scale:.{d}f}（{min(x)*scale:.{d}f}–{max(x)*scale:.{d}f}）"


L += ["## A. 延後窗核對（乾淨）", "", "| 融合 | 範圍 | 延後窗／全部 | 整場延後窗 | 受影響（節點, 秒） | 其中本身 located／hold | 其中最終可准入 | D2 pending 窗 | 等待秒數 |", "|---|---|---|---|---|---|---|---|---|"]
for k, x in au.items():
    v, span = k.split("|")
    L.append(f"| {v} | {'全序列' if span == 'all' else '評估區間'} | {x['late_windows']}／{x['total_windows']} | {x['whole_window']} | {x['late_nodes']} | {x['late_flagged']} | {x['late_admissible']} | {x['d2_pending']} | {x['waits']} |")
for v, title in (("v21", "B. 主結果：融合 v2.1（Δ_A = 0、D0）"), ("v1", "D. 對照：融合 v1")):
    L += ["", f"## {title}", "", "中位數（最小–最大），8 個開發 seed；%，regret 為 ms。攻擊列為 7 個攻擊節點之合併序列。"]
    for book, bt in (("same_second", "當秒決策（主）"), ("deferred", "允許延後決策的可用性")):
        L += ["", f"### {v}・{bt}", "", "| 情境 | 政策 | 決策可用 | 准入節點之已排程占用占比 | 准入節點之已排程占用量（28 RB 尺度／秒） | 最佳節點被濾 | 誤選 | 誘導 | regret |", "|---|---|---|---|---|---|---|---|---|"]
        for atk, at in ATK:
            for p in POL:
                g = lambda m, sc=100, d=1: mr(vals(v, atk, book, p, m), sc, d)
                L.append(f"| {at} | {p} | {g('availability')} | {g('sched_share_admitted')} | {g('sched_admitted_prb28', 1)} | {g('opt_excluded')} | {g('wrong')} | {g('lured')} | {g('regret_ms', 1, 3)} |")
    L += ["", f"### {v}・等待時間（延後版；C_none 為 0）", "", "| 情境 | 平均等待（秒／評估窗） | 需等待窗占比 % | 最大等待（秒） |", "|---|---|---|---|"]
    for atk, at in ATK:
        L.append(f"| {at} | {mr(vals(v, atk, 'deferred', 'C_strict', 'mean_wait_s'), 1, 3)} | {mr(vals(v, atk, 'deferred', 'C_strict', 'waited_share'), 100, 1)} | {max(vals(v, atk, 'deferred', 'C_strict', 'max_wait_s')):.0f} |")
    L += ["", f"### {v}・C_strict − C_none（逐 seed 配對差）", "", "| 情境 | 算法 | 指標 | 中位數 | 最小–最大 | C_strict 較低之 seed 數 |", "|---|---|---|---|---|---|"]
    for atk, at in ATK[1:]:
        for book in ("same_second", "deferred"):
            for m, sc, unit in (("lured", 100, "誘導（百分點）"), ("regret_ms", 1, "regret（ms）")):
                d = [(a - b) * sc for a, b in zip(vals(v, atk, book, "C_strict", m), vals(v, atk, book, "C_none", m))]
                L.append(f"| {at} | {'當秒' if book == 'same_second' else '延後'} | {unit} | {st.median(d):.3f} | {min(d):.3f}～{max(d):.3f} | {sum(x < 0 for x in d)}／{len(d)} |")
L += ["", "## C. 揭露：原生回報值與實體層排程之落差（乾淨）", "", "| seed | 涵蓋率（全序列） | 涵蓋率（評估區間） | 超出 0.5 PRB 之 (cell, 窗)／比對數 | 缺報 | 原生−實體層最大（PRB） |", "|---|---|---|---|---|---|"]
for s in seeds:
    p = r["prb_checks"][s]
    L.append(f"| {s} | {p['coverage_all']:.3f} | {p['coverage_eval']:.3f} | {p['over_tol_abs']}／{p['n']} | {len(p['missing'])} | {p['max_native_minus_phy']:.3f} |")
L += ["", "以原生值算之准入占比（v2.1、當秒；不入主表）：", "", "| 情境 | 政策 | 原生值占比 % | 實體層占比 % |", "|---|---|---|---|"]
for atk, at in ATK:
    for p in POL[1:3]:
        L.append(f"| {at} | {p} | {mr(vals('v21', atk, 'same_second', p, 'native_share_admitted'), 100)} | {mr(vals('v21', atk, 'same_second', p, 'sched_share_admitted'), 100)} |")
open(OUT, "w").write("\n".join(L) + "\n")
print("ok", OUT)
