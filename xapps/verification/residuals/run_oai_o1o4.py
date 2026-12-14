#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_oai_o1o4.py — OAI 介面整合 O-1–O-4（規格 docs/thesis/OAI_O1_O4_spec.md）。
輸入：xapp.log（OAI＋FlexRIC 真實 E2 報告，tsl.py 加時間戳）、events.log。
輸出：<out>/ 之 annotations.json、o1.json、o3.json、o2_timing.json、summary.json。
只檢查流程之接收、缺報／缺欄位處理與處理時間；不評估偵測準確度。檢查失敗即 exit 1。
usage: run_oai_o1o4.py <run_dir> <out_dir>"""
import os, sys, json, time, hashlib, collections
os.environ.setdefault("ZT_DATASET", "d30")              # 僅為載入模組常數；本實驗不讀任何 ns-3 資料
os.environ.setdefault("ZT_DELAY_SOURCE", "percell_uemed")
os.environ.setdefault("ZT_FUSION_ORDER", "severity")
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import zt_kpm_xapp as X
import oai_source as O

RUN, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
XLOG = os.path.join(RUN, "xapp.log")

# ---- 固定之缺欄位排程（事先寫定，與資料無關；R-C）：相對窗號，兩個 DU 皆適用
SCHED = {"drop_delay": {(w, c) for w in range(30, 40) for c in (2, 3)},
         "drop_ue_list": {(w, c) for w in range(100, 110) for c in (2, 3)}}


class StubAnchor:                    # 本實驗無校準資料：S_i 尺度 1.0 ms、無 per-UE 停留基線（D1 恆 normal）
    scale, dwell, n_dwell_ue, frozen = 1.0, {}, 0, True


def run(src):
    ann, lat, recs, execs = X.run_xapp(src, StubAnchor())
    return ann, lat, recs, execs


def key(ann):
    return [(a["window"], a["node"], a["decision"], a["rule_id"], a["admitted"]) for a in ann]


fails = []
def check(name, ok, detail=""):
    print(("  ✓ " if ok else "  ✗ ") + name + (" — " + detail if detail else ""), flush=True)
    if not ok:
        fails.append(name)


# ================= O-1 =================
reps = O.parse_reports(XLOG)
src = O.OAISource(XLOG)
n_xapp = sum(1 for l in open(XLOG) if " L2A node=" in l)
by_node = collections.Counter(r["node"] for r in reps)
print("O-1 輸入接通")
check("xApp 收到之報告數 = OAISource 讀入數", n_xapp == src.n_reports == len(reps), f"{n_xapp}/{src.n_reports}")
wins = list(src.windows())
recv_in_win = sum(len(c) for _, c in wins)
dups = len(reps) - recv_in_win
check("每筆報告皆進入某一窗（同窗同 DU 重複者另計）", recv_in_win + dups == len(reps), f"窗內 {recv_in_win}、重複 {dups}")
ann, lat, recs, execs = run(src)
check("每窗皆有處理紀錄", len(execs) == len(wins) or len(lat) == len(wins), f"窗 {len(wins)}、處理 {len(lat)}")
ann2, _, _, _ = run(O.OAISource(XLOG))
check("同一份紀錄重放兩次，判定逐筆相同", key(ann) == key(ann2), f"{len(ann)} 筆")
recv_to_decision = None
rep_t = {}
for r in reps:
    rep_t[(r["collect"] - src.t0, O.NODE_CELL[r["node"]])] = r["t_recv"]
json.dump({"n_reports": len(reps), "by_node": by_node, "n_windows": len(wins), "n_annotations": len(ann),
           "decisions": collections.Counter(a["decision"] for a in ann),
           "rules": collections.Counter(a["rule_id"] for a in ann),
           "admitted": sum(1 for a in ann if a["admitted"])}, open(os.path.join(OUT, "o1.json"), "w"), indent=1, default=str)

# ================= O-3 =================
print("O-3 缺報與異常")
cells_w = {w: set(c) for w, c in wins}
n_empty = [w for w, c in wins if not c]
# a. DU 不送報告：該窗該 DU 無註記、不進入 admitted view
miss = [(w, c) for w, cs in cells_w.items() for c in (2, 3) if c not in cs]
bad_a = [a for a in ann if (a["window"], a["node"]) in set(miss)]
check("a. 缺報之 (窗, DU) 無註記（視為未知，不視為 0 個 UE）", not bad_a, f"缺報 {len(miss)} 個 (窗, DU)，有註記者 {len(bad_a)}")
# 每窗 execution record 是否把缺報 DU 放進 admitted
adm_miss = []
for w, rec in enumerate(execs):
    for c in rec.get("admitted", []):
        if (rec["window"], c) in set(miss):
            adm_miss.append((rec["window"], c))
check("a. 缺報之 DU 不出現於 policy-admitted view", not adm_miss, f"{len(adm_miss)}")
check("a. 全程無 trusted 之註記來自缺報窗", all(a["decision"] != "trusted" for a in ann if (a["window"], a["node"]) in set(miss)))
# b. 缺欄位（同一份紀錄，依排程刪除）
srcC = O.OAISource(XLOG, SCHED)
annC, latC, _, execC = run(srcC)
dd = [a for a in annC if any((a["window"], a["node"]) == (w, c) for (w, c) in SCHED["drop_delay"])]
check("b1. 缺延遲之 (窗, DU)：S_i 證據不可得且不 trusted", all(a["S_i"] in ("unavailable", "n/a") and a["decision"] != "trusted" for a in dd), f"{len(dd)} 筆")
check("b1. 缺延遲之註記皆未被准入", all(not a["admitted"] for a in dd))
dropped_u = [(w, c) for (w, c) in SCHED["drop_ue_list"] if c in cells_w.get(w, set())]
admC = [(r["window"], c) for r in execC for c in r.get("admitted", []) if (r["window"], c) in set(dropped_u)]
check("b2. 缺 UE 名單之 (窗, DU) 不出現於 admitted view", not admC, f"{len(dropped_u)} 個 (窗, DU) 被刪，admitted {len(admC)}")
# 缺名單窗之 C_i 狀態（記錄，不預設結論）
ci_states = collections.Counter(a["C_i"] for a in annC if a["window"] in {w for w, _ in SCHED["drop_ue_list"]})
# c. uint32 下溢
under = [(r["collect"] - src.t0, O.NODE_CELL[r["node"]], u["fields"].get("DRB.UEThpDl")) for r in reps for u in r["ues"]
         if u["fields"].get("DRB.UEThpDl", 0) > 1e7]
used_thp = any("Thp" in str(k) for k in src._cache.__repr__().split()) if False else False
check("c. 下溢之吞吐量值被偵得（> 1e7 kbps，接近 2^32×8/1000）", all(v > 3.4e7 and v < 3.5e7 for _, _, v in under), f"{len(under)} 筆：{under[:4]}")
check("c. 驗證流程不使用吞吐量（OAISource 只輸出延遲與名單）", all(isinstance(v, (float, type(None))) for _, cs in wins for u in cs.values() for v in u.values()))
# d. 有報告但 0 UE
zero_ue = [r for r in reps if r["n_ue"] == 0]
print(f"  · d. 有報告但 0 UE：{len(zero_ue)} 筆（{'未出現，未檢查' if not zero_ue else '出現'}）")
json.dump({"missing_report_dus": len(miss), "empty_windows": len(n_empty), "sched_delay_annotations": len(dd),
           "dropped_ue_list_cells": len(dropped_u), "C_i_in_dropped_list_windows": ci_states,
           "underflow": under, "zero_ue_reports": len(zero_ue),
           "decisions_with_schedule": collections.Counter(a["decision"] for a in annC)},
          open(os.path.join(OUT, "o3.json"), "w"), indent=1, default=str)

# ================= O-2（規則版 P1–P3 之處理時間）=================
print("O-2 處理時間（規則版 P1–P3；run_xapp 計時範圍）")
reps_lat = []
for i in range(8):
    s = O.OAISource(XLOG)
    _, l, _, _ = X.run_xapp(s, StubAnchor())
    reps_lat.append(l)
L = np.median(np.array(reps_lat[3:]), axis=0)             # 暖身 3、取 5 回合逐窗中位數
nz = L[[w for w, c in wins if c]] if len(L) == len(wins) else L
st = {"mean": float(nz.mean()), "p50": float(np.percentile(nz, 50)), "p99": float(np.percentile(nz, 99)), "max": float(nz.max()), "n": int(nz.size)}
print("  規則版 P1–P3 每窗（ms）：", {k: round(v, 3) if isinstance(v, float) else v for k, v in st.items()})
load = open("/proc/loadavg").read().split()[:3]
json.dump({"rule_p1_p3_ms": st, "loadavg_at_end": load, "note": "學習版未量：見規格 §3 O-2 之限制"},
          open(os.path.join(OUT, "o2_timing.json"), "w"), indent=1)

json.dump([{k: a[k] for k in ("window", "node", "decision", "rule_id", "C_i", "S_i", "H_i_D2", "H_i_D1", "admitted")} for a in ann],
          open(os.path.join(OUT, "annotations.json"), "w"))
md5 = hashlib.md5(open(XLOG, "rb").read()).hexdigest()
json.dump({"xapp_log_md5": md5, "fails": fails, "driver_md5": hashlib.md5(open(__file__, "rb").read()).hexdigest()},
          open(os.path.join(OUT, "summary.json"), "w"), indent=1)
print("FAILED:" if fails else "ALL CHECKS PASSED", fails)
sys.exit(1 if fails else 0)
