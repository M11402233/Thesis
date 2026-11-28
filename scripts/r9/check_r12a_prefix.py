#!/usr/bin/env python3
"""check_r12a_prefix.py — 防禦規格 v2 §13.5 之 P-1／P-2／P-3（唯讀）。
usage: check_r12a_prefix.py PREFIX_DIR ORIG_ROOT OUT.json [CUTOFF_S=3.0]
P-1：seed4200_on 與 seed4200_off 除 R12_anchor_events.txt 外逐位相同（du-cell／cu-cp／cu-up 之實際時鐘欄除外）。
P-2：各 seed 短跑與原 301 s run 於 t < CUTOFF 之紀錄逐位相同（兩邊皆有之檔案；E2 區間檔以 end ≤ CUTOFF；
     實際時鐘檔去掉第 1 欄、依報表序取前 CUTOFF 組）。
P-3：每名 UE 之錨點初始歸屬（UE_INIT_ACCESS）與其前最近之 CMD_CONNECT 目標一致，且等於原 run 之 UE 端首次
     SwitchToMmWave cell 與原 run 窗 0 之 mmWave 名單（R9_enb_uemap，state ∈ {3, 6}）；並比對 t < CUTOFF 內
     錨點 CMD_HO／GNB_HO_COMPLETE 與原 run 之 EnbHandoverStart／End（基地台寫出）——局部一致性，非可信性證明。"""
import collections
import gzip
import json
import os
import sys

PD, OR, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
CUT = float(sys.argv[4]) if len(sys.argv) > 4 else 3.0
WALL = ("du-cell-", "cu-cp-cell-", "cu-up-cell-")
SKIP = {"run.log", "R12_anchor_events.txt", "mem_trace.tsv", "meta.txt", "K4_DEVIATION.txt",
        "check_r9_outputs.json", "check_r9_outputs.err"}
TCOL = {"MmWaveSwitchStats.txt": 1, "RxPacketTrace.txt": 1}
MS = {"DlRxPhyStats.txt", "DlTxPhyStats.txt", "UlRxPhyStats.txt", "UlTxPhyStats.txt"}       # 時間單位 ms
LAST_EPOCH = {"DlPdcpStats.txt", "DlRlcStats.txt", "UlPdcpStats.txt", "UlRlcStats.txt"}    # ns-3 每期覆寫，只留最後一期：不可前綴比對
WHOLE = {"ues.txt", "enbs.txt"}                                                             # 初始位置，整檔比對


def stream(path):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt", errors="surrogateescape") as f:
        for x in f:
            yield x.rstrip("\n")


def lines(path):
    return list(stream(path))


def files(d):
    out = {}
    for n in os.listdir(d):
        p = os.path.join(d, n)
        if os.path.isfile(p):
            out[n[:-3] if n.endswith(".gz") else n] = p
    return out


def is_hdr(x):
    return x.startswith("%") or (x and not x[0].isdigit() and x.split()[0] not in ("DL", "UL", "SwitchToMmWave", "SwitchToLte"))


def prefix(name, path, slack=5.0):
    """串流讀取，回傳 (t < CUT 之行（含表頭）, 方式)；時間超過 CUT + slack 即停（輸出大致依時間排序）。無法判讀者回傳 (None, 原因)"""
    out, how, key, grp, last = [], None, None, 0, None
    if name in LAST_EPOCH:
        return None, "last_epoch_only"
    if name in WHOLE:
        return lines(path), "whole"
    if name == "bsState.txt":                                                               # 欄 1 為實際時鐘
        L = lines(path)
        return [L[0]] + [" ".join(x.split()[:1] + x.split()[2:]) for x in L[1:] if x and float(x.split()[0]) <= CUT + 1e-9], "col0<=cut_drop_wallclock"
    for x in stream(path):
        if not x:
            continue
        if name.startswith(WALL):
            if not out and not x[0].isdigit():
                out.append(x); continue
            ts, rest = x.split(",", 1)
            if ts != last:
                grp += 1; last = ts
            if grp > int(CUT):
                break
            out.append(rest); how = f"wallclock_groups<={int(CUT)}"; continue
        if is_hdr(x):
            out.append(x)
            if key is None and x.startswith("% start\tend"):
                key = "interval"
            elif key is None and x.startswith("% timeNs"):
                key = "ns"
            continue
        try:
            if key == "interval":
                e = float(x.split("\t")[1]); t = e / 1e9 if e > 1e6 else e; keep = t <= CUT + 1e-9; how = "interval_end<=cut"
            elif key == "ns":
                t = int(x.split("\t")[0]) / 1e9; keep = t < CUT; how = "timeNs<cut"
            else:
                c = TCOL.get(name, 0); t = float(x.split()[c]) / (1000.0 if name in MS else 1.0); keep = t < CUT; how = f"col{c}<cut" + ("_ms" if name in MS else "")
        except (ValueError, IndexError):
            return None, "unparsed"
        if keep:
            out.append(x)
        elif t > CUT + slack:
            break
    return out, how


res = {"cutoff_s": CUT, "P1": {}, "P2": {}, "P3": {}}
ok = True
# ---------- P-1 ----------
a, b = files(os.path.join(PD, "seed4200_on")), files(os.path.join(PD, "seed4200_off"))
p1 = {"only_on": sorted(set(a) - set(b)), "only_off": sorted(set(b) - set(a)), "differ": []}
for n in sorted(set(a) & set(b)):
    if n == "bsState.txt":
        same = [" ".join(x.split()[:1] + x.split()[2:]) for x in lines(a[n])] == [" ".join(x.split()[:1] + x.split()[2:]) for x in lines(b[n])]
    elif n == "run.log" or n.startswith(WALL):
        A = [x.split(",", 1)[-1] for x in stream(a[n])] if n.startswith(WALL) else lines(a[n])
        B = [x.split(",", 1)[-1] for x in stream(b[n])] if n.startswith(WALL) else lines(b[n])
        same = A == B
    else:
        same = open(a[n], "rb").read() == open(b[n], "rb").read()
    if n == "bsState.txt" or n.startswith(WALL):
        p1.setdefault("wallclock_stripped", []).append(n)
    if not same:
        p1["differ"].append(n)
p1["compared"] = len(set(a) & set(b))
p1["pass"] = p1["only_on"] == ["R12_anchor_events.txt"] and not p1["only_off"] and not p1["differ"]
res["P1"] = p1; ok &= p1["pass"]
# ---------- P-2／P-3 ----------
for s in range(4200, 4208):
    d = os.path.join(PD, f"seed{s}_on"); o = os.path.join(OR, f"D50PH_ues50_t300_seed{s}_aux")
    F, G = files(d), files(o)
    r = {"compared": [], "differ": {}, "unparsed": [], "short_only": sorted(set(F) - set(G) - SKIP), "orig_only": sorted(set(G) - set(F) - SKIP)}
    for n in sorted((set(F) & set(G)) - SKIP):
        A, how = prefix(n, F[n]); B, _ = prefix(n, G[n])
        if A is None or B is None:
            r["unparsed"].append(f"{n}:{how}"); continue
        r["compared"].append(n)
        if A != B:
            i = next((k for k, (x, y) in enumerate(zip(A, B)) if x != y), min(len(A), len(B)))
            r["differ"][n] = dict(how=how, n_short=len(A), n_orig=len(B), first_diff_line=i,
                                  short=A[i][:160] if i < len(A) else None, orig=B[i][:160] if i < len(B) else None)
    r["pass"] = not r["differ"] and bool(r["compared"])
    res["P2"][s] = r; ok &= r["pass"]
    # P-3
    ev = [x.split("\t") for x in lines(os.path.join(d, "R12_anchor_events.txt"))[1:] if x]
    last_cmd, init, cnt = {}, {}, collections.Counter(x[1] for x in ev)
    mism = []
    for t, e, x, aa, bb in ev:
        if e == "CMD_CONNECT":
            last_cmd[x] = aa
        elif e == "UE_INIT_ACCESS" and x not in init:
            init[x] = (int(t), aa)
            if last_cmd.get(x) != aa:
                mism.append(dict(imsi=x, init=aa, cmd=last_cmd.get(x)))
    ue_first = {}
    for x in stream(os.path.join(o, "MmWaveSwitchStats.txt")):
        p = x.split()
        if p and p[0] == "SwitchToMmWave" and p[2] not in ue_first:
            ue_first[p[2]] = p[3]
    w0 = {}
    for x in stream(os.path.join(o, "R9_enb_uemap.txt")):
        p = x.split("\t")
        if len(p) == 5 and p[0] == "1000500000" and p[1] != "1" and p[4] in ("3", "6"):
            w0.setdefault(p[3], set()).add(p[1])
    vs_ue = [x for x in init if ue_first.get(x) != init[x][1]]
    early_ho = {p[1] for p in (y.split() for y in stream(os.path.join(o, "EnbHandoverStartStats.txt"))) if p and float(p[0]) < 1.0005}
    vs_w0 = [x for x in init if x in w0 and x not in early_ho and w0[x] != {init[x][1]}]
    hs = collections.Counter((p[1], p[4]) for p in (y.split() for y in stream(os.path.join(o, "EnbHandoverStartStats.txt"))) if p and float(p[0]) < CUT)
    he = collections.Counter((p[1], p[2]) for p in (y.split() for y in stream(os.path.join(o, "EnbHandoverEndStats.txt"))) if p and float(p[0]) < CUT)
    ah = collections.Counter((x[2], x[4]) for x in ev if x[1] == "CMD_HO" and int(x[0]) < CUT * 1e9)
    ac = collections.Counter((x[2], x[3]) for x in ev if x[1] == "GNB_HO_COMPLETE" and int(x[0]) < CUT * 1e9)
    r3 = dict(event_counts=dict(cnt), n_init=len(init), latest_init_ns=max((v[0] for v in init.values()), default=None),
              init_vs_cmd_mismatch=mism, init_vs_ue_side_mismatch=vs_ue, init_vs_w0_list_mismatch=vs_w0, w0_checked=len([x for x in init if x in w0 and x not in early_ho]), w0_missing=len(set(init) - set(w0)),
              ho_cmd_vs_enb_start={"anchor": sum(ah.values()), "enb": sum(hs.values()), "same_multiset": ah == hs},
              ho_complete_vs_enb_end={"anchor": sum(ac.values()), "enb": sum(he.values()), "same_multiset": ac == he})
    r3["pass"] = len(init) == 50 and not mism and not vs_ue and not vs_w0
    res["P3"][s] = r3; ok &= r3["pass"]
res["all_pass"] = bool(ok)
json.dump(res, open(OUT, "w"), indent=1, ensure_ascii=False)
print("P1", res["P1"]["pass"], {s: (res["P2"][s]["pass"], len(res["P2"][s]["compared"]), res["P3"][s]["pass"]) for s in res["P2"]}, "ALL", ok)
