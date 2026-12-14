#!/usr/bin/env python3
"""R-5 驗收（規格 docs/thesis/OAI_C_dataset_spec.md §8.2；判準於執行前寫定，不得事後調整）。
只讀 r5.sh 之輸出目錄 W，寫 W/r5_check.json。usage: r5_check.py W N K DUR"""
import json, os, re, statistics, sys

RTT_BASE_MS = 35.0          # R-0（1 DU 1 UE，hub）之平均 RTT（OAI_C_feasibility_log.md）
C_KPM, C_LOSS, C_RTT, C_HO_DONE = 0.98, 0.01, 2.0, 0.95
HO_GUARD_S = 10              # 換手 UE 之 ping 遺失排除觸發前後各 10 s


def main():
    W, N, K, DUR = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    NU = N * K
    run = open(os.path.join(W, "run.log")).read()
    tup = int(re.search(r"^R_UP (\d+)", run, re.M).group(1))
    res, ok = {}, {}
    umap = [l.split() for l in open(os.path.join(W, "ue_map.txt")) if not l.startswith("#")]
    res["attached"] = len(umap); ok["attach_all"] = len(umap) == NU
    # KPM：每個 DU 節點於穩定期 [R_UP+10, R_UP+DUR−10) 每秒一筆
    sec = {}
    for l in open(os.path.join(W, "xapp.log"), errors="replace"):
        m = re.search(r"L2A node=(\S+) collectStartTime=(\d+)", l)
        if m:
            sec.setdefault(m.group(1), set()).add(int(m.group(2)))
    span = set(range(tup + 10, tup + DUR - 10))
    cov = {n: len(s & span) / len(span) for n, s in sec.items()}
    res["kpm_nodes"] = len(sec); res["kpm_coverage"] = cov
    ok["kpm_nodes"] = len(sec) == N
    ok["kpm_coverage"] = bool(cov) and min(cov.values()) >= C_KPM
    # 換手
    ho = [l.split() for l in open(os.path.join(W, "ho_log.txt")) if not l.startswith("#")]
    n_ho = len(ho); n_done = sum(r[7] == "1" for r in ho); n_match = sum(r[6] == "1" for r in ho)
    res["ho"] = dict(scheduled=n_ho, completed=n_done, target_match=n_match)
    ok["ho_completed"] = n_ho > 0 and n_done / n_ho >= C_HO_DONE
    ok["ho_target_match"] = n_ho > 0 and n_match == n_ho
    guard = {}
    for r in ho:
        guard.setdefault(int(r[1]), []).append(float(r[8]))
    # ping：遺失（排除換手 UE 之觸發前後 HO_GUARD_S）與 RTT 中位數
    per = {}
    for u in range(1, NU + 1):
        p = os.path.join(W, f"ping_u{u}.log")
        got = {}
        for l in open(p, errors="replace"):
            m = re.match(r"\[(\d+\.\d+)\] .*icmp_seq=(\d+) .*time=([\d.]+) ms", l)
            if m:
                got[int(m.group(2))] = (float(m.group(1)), float(m.group(3)))
        sent = DUR * 5
        t_first = min((t for t, _ in got.values()), default=None)
        excl = set()
        if t_first is not None and u in guard:     # 以第一筆回覆時間推估各 seq 之送出時間（間隔 0.2 s）
            t0 = t_first - 0.2 * (min(got) - 1)
            for s in range(1, sent + 1):
                ts = t0 + 0.2 * (s - 1)
                if any(abs(ts - g) <= HO_GUARD_S for g in guard[u]):
                    excl.add(s)
        base = [s for s in range(1, sent + 1) if s not in excl]
        lost = sum(s not in got for s in base)
        rtts = [got[s][1] for s in base if s in got]
        per[u] = dict(loss=lost / len(base) if base else None, rtt_median_ms=statistics.median(rtts) if rtts else None,
                      excluded=len(excl))
    res["ping"] = per
    ok["ping_loss"] = all(v["loss"] is not None and v["loss"] <= C_LOSS for v in per.values())
    ok["rtt_not_inflated"] = all(v["rtt_median_ms"] is not None and v["rtt_median_ms"] <= C_RTT * RTT_BASE_MS for v in per.values())
    m = re.search(r"R_DONE \d+ load=([\d.]+)", run)
    res["load_at_end"] = float(m.group(1)) if m else None
    res["pass"] = ok; res["all_pass"] = all(ok.values())
    res["criteria"] = dict(kpm=C_KPM, loss=C_LOSS, rtt=f"≤ {C_RTT}× {RTT_BASE_MS} ms", ho_done=C_HO_DONE, ho_guard_s=HO_GUARD_S)
    json.dump(res, open(os.path.join(W, "r5_check.json"), "w"), indent=1)
    for k, v in ok.items():
        print(f"{'✓' if v else '✗'} {k}")
    print("ALL PASS" if res["all_pass"] else "FAIL（停下回報，不調參數）")


if __name__ == "__main__":
    main()
