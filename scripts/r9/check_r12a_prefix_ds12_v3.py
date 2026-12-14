#!/usr/bin/env python3
"""check_r12a_prefix_ds12.py — 由 check_r12a_prefix.py 複製，改 D-S12（12 UE：原 run 目錄名、UE 數）（DS12_transfer_spec.md v1）。原檔說明： 防禦規格 v2 §13.5 之 P-1／P-2／P-3（唯讀）。
usage: check_r12a_prefix.py PREFIX_DIR ORIG_ROOT OUT.json [CUTOFF_S=3.0]
P-1：seed4200_on 與 seed4200_off 除 R12_anchor_events.txt 外逐位相同（du-cell／cu-cp／cu-up 之實際時鐘欄除外）。
P-2：各 seed 短跑與原 301 s run 於 t < CUTOFF 之紀錄逐位相同（兩邊皆有之檔案；E2 區間檔以 end ≤ CUTOFF；
     實際時鐘檔去掉第 1 欄、依報表序取前 CUTOFF 組）。
P-3：每名 UE 之錨點初始歸屬（UE_INIT_ACCESS）與其前最近之 CMD_CONNECT 目標一致，且等於原 run 之 UE 端首次
     SwitchToMmWave cell 與原 run 窗 0 之 mmWave 名單（R9_enb_uemap，state ∈ {3, 6}）；並比對 t < CUTOFF 內
     錨點 CMD_HO／GNB_HO_COMPLETE 與原 run 之 EnbHandoverStart／End（基地台寫出）——局部一致性，非可信性證明。
v2（2026-11-29，使用者同意；第一版結果 check.json 保留，第一版程式見 git 88feaec）——只改檔案讀法：
 (a) R7b_rlc_rx_tag_hist.txt 為程式結束時寫出之整場累計直方圖（lte-rlc-am.cc）：不適用前綴比對，其前 CUTOFF 秒「未驗證」
     （同長度之開／關比對仍由 P-1 涵蓋）。
 (b) 窗 0 名單改依報表類型（含 mmWave cell 列之時點）與窗編號（k = t//1e9 − 1，同 ho_fusion.load）選取；列出每 seed 之
     總數、排除原因、實際比對數、不一致數；比對數 0 → 失敗。
 (c) EnbHandoverEndStats 欄位為 time imsi rnti targetCell（mmwave-bearer-stats-connector.cc）：cell 取第 4 欄。
     跨 CUTOFF 之配對事件另列 crosses_boundary（不算遺失、也不算配對通過）。
 OUT 已存在即拒絕執行。
v3（2026-12-01，使用者同意；DS12_transfer_spec.md §10；v2 程式與 check.json 保留）——只改實際時鐘檔讀法：
 秒序改由同一 run 全部 du-cell／cu-cp／cu-up 檔之報表時間聯集決定（原為各檔自身第 1–3 個相異時間戳；
 稀疏 cell 某些秒沒有列時會讀到 CUTOFF 之後）。聯集前 CUTOFF 個時間戳間距須恰 1000 ms，否則停。判準不改。"""
import collections
import gzip
import json
import os
import sys

PD, OR, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
CUT = float(sys.argv[4]) if len(sys.argv) > 4 else 3.0
if os.path.exists(OUT):
    sys.exit(f"拒絕覆寫既有輸出：{OUT}")
WALL = ("du-cell-", "cu-cp-cell-", "cu-up-cell-")
SKIP = {"run.log", "R12_anchor_events.txt", "mem_trace.tsv", "meta.txt", "K4_DEVIATION.txt",
        "check_r9_outputs.json", "check_r9_outputs.err"}
TCOL = {"MmWaveSwitchStats.txt": 1, "RxPacketTrace.txt": 1}
MS = {"DlRxPhyStats.txt", "DlTxPhyStats.txt", "UlRxPhyStats.txt", "UlTxPhyStats.txt"}       # 時間單位 ms
LAST_EPOCH = {"DlPdcpStats.txt", "DlRlcStats.txt", "UlPdcpStats.txt", "UlRlcStats.txt"}    # ns-3 每期覆寫，只留最後一期：不可前綴比對
WHOLE = {"ues.txt", "enbs.txt"}                                                             # 初始位置，整檔比對
RUN_CUMULATIVE = {"R7b_rlc_rx_tag_hist.txt"}                                                # 程式結束時寫出之整場累計：不適用前綴比對
MMW = {str(c) for c in range(2, 9)}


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


def window0_lists(path):
    """窗 0 之 mmWave 名單：含 mmWave cell 列之時點中 k = t//1e9 − 1 = 0 者（須恰一個）。回傳 (T0_ns, {imsi: [(cell, state)]}, cells)。"""
    by_t = collections.defaultdict(list)
    for x in stream(path):
        p = x.split()
        if not p or p[0] == "%":
            continue
        t = int(p[0])
        if t // 10**9 - 1 > 0:
            break
        if t // 10**9 - 1 == 0:
            by_t[t].append((p[1], p[3], p[4]))
    mm = [t for t, rows in by_t.items() if any(c in MMW for c, _, _ in rows)]
    if len(mm) != 1:
        return None, {}, []
    L = collections.defaultdict(list)
    for c, i, st in by_t[mm[0]]:
        if c in MMW:
            L[i].append((c, st))
    return mm[0], dict(L), sorted({c for c, _, _ in by_t[mm[0]] if c in MMW})


def pair_boundary(anchor, enb):
    """anchor／enb：[(t_s, key)]（兩邊皆含 CUT 之後者）。同 key 依時間序一一配對。
    matched：兩者皆 < CUT；crosses_boundary：恰一者 < CUT；unmatched：< CUT 而無對應者。"""
    A, B = collections.defaultdict(list), collections.defaultdict(list)
    for t, k in anchor:
        A[k].append(t)
    for t, k in enb:
        B[k].append(t)
    out = {"anchor_before_cut": sum(t < CUT for t, _ in anchor), "enb_before_cut": sum(t < CUT for t, _ in enb),
           "matched": 0, "max_abs_dt_s_matched": 0.0, "crosses_boundary": [], "unmatched_anchor": [], "unmatched_enb": []}
    for k in sorted(set(A) | set(B)):
        a, b = sorted(A[k]), sorted(B[k])
        for i in range(max(len(a), len(b))):
            ta = a[i] if i < len(a) else None
            tb = b[i] if i < len(b) else None
            ia, ib = ta is not None and ta < CUT, tb is not None and tb < CUT
            if ia and ib:
                out["matched"] += 1
                out["max_abs_dt_s_matched"] = max(out["max_abs_dt_s_matched"], round(abs(ta - tb), 6))
            elif (ia and tb is not None) or (ib and ta is not None):
                out["crosses_boundary"].append(dict(key=list(k), anchor_s=ta, enb_s=tb))
            elif ia:
                out["unmatched_anchor"].append(dict(key=list(k), anchor_s=ta))
            elif ib:
                out["unmatched_enb"].append(dict(key=list(k), enb_s=tb))
    return out


_WALL_CACHE = {}


def wall_stamps(d):
    """run 目錄 d 全部實際時鐘檔之報表時間聯集中，最早 int(CUT) 個（毫秒整數）。"""
    if d not in _WALL_CACHE:
        U = set()
        for n, p in files(d).items():
            if not n.startswith(WALL):
                continue
            seen = set()
            for x in stream(p):
                if x and x[0].isdigit():
                    seen.add(int(x.split(",", 1)[0]))
                    if len(seen) > int(CUT) + 5:       # 各檔依時間排序
                        break
            U |= seen
        first = sorted(U)[:int(CUT)]
        if len(first) != int(CUT) or any(b - a != 1000 for a, b in zip(first, first[1:])):
            sys.exit(f"✗ {d} 之報表時間聯集非連續 1 s：{first}")
        _WALL_CACHE[d] = first
    return _WALL_CACHE[d]


def prefix(name, path, slack=5.0):
    """串流讀取，回傳 (t < CUT 之行（含表頭）, 方式)；時間超過 CUT + slack 即停（輸出大致依時間排序）。無法判讀者回傳 (None, 原因)"""
    out, how, key = [], None, None
    if name in LAST_EPOCH:
        return None, "last_epoch_only"
    if name in RUN_CUMULATIVE:
        return None, "whole_run_cumulative"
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
            allowed = wall_stamps(os.path.dirname(path))
            how = f"wallclock_run_union_first_{int(CUT)}"
            if int(ts) > allowed[-1]:
                break
            if int(ts) not in allowed:
                sys.exit(f"✗ {path} 有不在聯集時間軸之時間戳 {ts}")
            out.append(rest); continue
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


res = {"checker": "v3", "cutoff_s": CUT, "P1": {}, "P2": {}, "P3": {}}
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
p1["whole_run_cumulative_identical"] = {n: (n in a and n in b and n not in p1["differ"]) for n in sorted(RUN_CUMULATIVE)}
p1["pass"] = p1["only_on"] == ["R12_anchor_events.txt"] and not p1["only_off"] and not p1["differ"]
res["P1"] = p1; ok &= p1["pass"]
# ---------- P-2／P-3 ----------
for s in range(4200, 4208):
    d = os.path.join(PD, f"seed{s}_on"); o = os.path.join(OR, f"DS12_ues12_t300_seed{s}_aux")
    F, G = files(d), files(o)
    r = {"compared": [], "differ": {}, "unparsed": [], "prefix_not_verified": {}, "no_data_rows_in_prefix": [], "short_only": sorted(set(F) - set(G) - SKIP), "orig_only": sorted(set(G) - set(F) - SKIP)}
    for n in sorted((set(F) & set(G)) - SKIP):
        A, how = prefix(n, F[n]); B, _ = prefix(n, G[n])
        if how in ("last_epoch_only", "whole_run_cumulative"):
            r["prefix_not_verified"][n] = how; continue
        if A is None or B is None:
            r["unparsed"].append(f"{n}:{how}"); continue
        r["compared"].append(n)
        if not any(y and not y.startswith("%") for y in A):
            r["no_data_rows_in_prefix"].append(n)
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
    vs_ue = [x for x in init if ue_first.get(x) != init[x][1]]
    t0, w0, w0_cells = window0_lists(os.path.join(o, "R9_enb_uemap.txt"))
    starts = [y.split() for y in stream(os.path.join(o, "EnbHandoverStartStats.txt"))]      # time imsi rnti src tgt
    ends = [y.split() for y in stream(os.path.join(o, "EnbHandoverEndStats.txt"))]          # time imsi rnti tgt
    early_ho = {p[1] for p in starts if p and t0 is not None and float(p[0]) * 1e9 <= t0}
    excl = {"handover_started_before_list_time": [], "not_in_any_mmwave_list": [], "listed_only_in_other_state": {}}
    chk, vs_w0 = [], []
    for x in sorted(init, key=int):
        if x in early_ho:
            excl["handover_started_before_list_time"].append(x)
        elif x not in w0:
            excl["not_in_any_mmwave_list"].append(x)
        elif not any(st in ("3", "6") for _, st in w0[x]):
            excl["listed_only_in_other_state"][x] = w0[x]
        else:
            chk.append(x)
            if {c for c, st in w0[x] if st in ("3", "6")} != {init[x][1]}:
                vs_w0.append(dict(imsi=x, init=init[x][1], listed=w0[x]))
    w0r = dict(list_time_ns=t0, mmwave_cells_at_list_time=w0_cells, total=len(init),
               excluded_counts={k: len(v) for k, v in excl.items()}, excluded=excl, compared=len(chk), mismatch=vs_w0)
    hs = pair_boundary([(int(x[0]) / 1e9, (x[2], x[4])) for x in ev if x[1] == "CMD_HO"],
                       [(float(p[0]), (p[1], p[4])) for p in starts if p and float(p[0]) < 4.0])
    he = pair_boundary([(int(x[0]) / 1e9, (x[2], x[3])) for x in ev if x[1] == "GNB_HO_COMPLETE"],
                       [(float(p[0]), (p[1], p[3])) for p in ends if p and float(p[0]) < 4.0])
    rnti_a = collections.Counter((x[2], x[3], x[4]) for x in ev if x[1] == "GNB_HO_COMPLETE" and int(x[0]) < CUT * 1e9)
    rnti_e = collections.Counter((p[1], p[3], p[2]) for p in ends if p and float(p[0]) < CUT)
    he["imsi_cell_rnti_multiset_equal_before_cut"] = rnti_a == rnti_e
    r3 = dict(event_counts=dict(cnt), n_init=len(init), latest_init_ns=max((v[0] for v in init.values()), default=None),
              init_vs_cmd_mismatch=mism, init_vs_ue_side_mismatch=vs_ue, init_vs_w0_list=w0r,
              local_consistency_ho_cmd_vs_enb_start=hs, local_consistency_ho_complete_vs_enb_end=he)
    r3["pass"] = len(init) == 12 and not mism and not vs_ue and t0 is not None and len(chk) > 0 and not vs_w0
    res["P3"][s] = r3; ok &= r3["pass"]
res["all_pass"] = bool(ok)
json.dump(res, open(OUT, "w"), indent=1, ensure_ascii=False)
print("P1", res["P1"]["pass"], {s: (res["P2"][s]["pass"], len(res["P2"][s]["compared"]), res["P3"][s]["pass"]) for s in res["P2"]}, "ALL", ok)
