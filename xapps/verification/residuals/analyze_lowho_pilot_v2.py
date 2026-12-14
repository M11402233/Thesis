#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""analyze_lowho_pilot_v2.py — D50PH_lowHO_pilot_v2_spec.md §3。指標函式沿用 analyze_lowho_pilot.metrics（不改）。
usage: analyze_lowho_pilot_v2.py V1_DIR V2_DIR OUT.json"""
import filecmp, json, os, sys
from analyze_lowho_pilot import metrics

RUNS = ("T3", "T6", "T10", "F255")
ORDER = ("F255", "T3", "T6", "T10")             # 達標者依此序取第一個
NO_SERV_MAX = 0.05


def main(v1, v2, out):
    if os.path.exists(out):
        sys.exit("拒絕覆寫 " + out)
    s1, s2 = (open(os.path.join(d, "summary.txt")).read() for d in (v1, v2))
    if "base rc=0 " not in s1:
        sys.exit("✗ v1 base 未正常結束")
    if any(f" {v} rc=" not in s2 for v in RUNS):
        sys.exit("✗ 尚有 run 未結束")
    res, invalid = {"base": metrics(os.path.join(v1, "base"))[0]}, {}
    if res["base"]["windows"] != 30:
        sys.exit("✗ base 名單缺窗")
    for v in RUNS:
        if f" {v} rc=0 " not in s2:
            invalid[v] = "未正常結束"; continue
        try:
            r = metrics(os.path.join(v2, v))[0]
        except Exception as e:                   # 名單缺窗／讀檔失敗 → 該值無效，如實列出
            invalid[v] = repr(e); continue
        if r["windows"] != 30:
            invalid[v] = f"名單缺窗 {r['windows']}"; continue
        r["events_differ_from_base"] = not all(filecmp.cmp(os.path.join(v1, "base", f), os.path.join(v2, v, f), shallow=False)
                                               for f in ("EnbHandoverStartStats.txt", "EnbHandoverEndStats.txt"))
        r["R_over_base"] = r["R"] / res["base"]["R"]
        r["meets_target"] = r["R"] <= res["base"]["R"] / 5
        r["no_serving_ok"] = r["no_mmw_serving_share"] <= NO_SERV_MAX
        res[v] = r
    ok = [v for v in RUNS if v in res]
    effective = bool(ok) and all(res[v]["events_differ_from_base"] for v in ok) and "T3" in res and "T10" in res and res["T10"]["R"] < res["T3"]["R"]
    chosen = next((v for v in ORDER if effective and v in res and res[v]["meets_target"] and res[v]["no_serving_ok"]), None)
    o = {"runs": res, "invalid": invalid, "parameter_effective": effective, "target_R": res["base"]["R"] / 5, "chosen": chosen}
    json.dump(o, open(out, "w"), indent=1)
    print(json.dumps(o, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
