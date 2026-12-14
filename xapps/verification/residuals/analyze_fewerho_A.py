#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""analyze_fewerho_A.py — D50PH_fewerHO_supplement_spec.md §2。逐 seed：F255 31 秒短跑 vs D-50PH 正式資料同 seed 同區間（t ∈ [1,31)）。
指標函式沿用 analyze_lowho_pilot.metrics（不改）。只讀換手事件與連線名單，不算任何偵測指標。
usage: analyze_fewerho_A.py PILOT_DIR REF_ROOT OUT.json
  PILOT_DIR/F255_<seed>/、REF_ROOT/<seed>/（各含 EnbHandoverStartStats、EnbHandoverEndStats、R9_enb_uemap）。
  seed 4200 之 F255 取自 pilot v2（已跑；只併報，不入判定）"""
import json, os, sys
from analyze_lowho_pilot import metrics

NEW, EXTRA = (4201, 4202, 4203, 4204), 4200
RATIO, NO_SERV_MAX = 0.6, 0.05
V2_F255 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../data/pilot_d50_lowho_v2/F255")


def main(pilot, ref, out):
    if os.path.exists(out):
        sys.exit("拒絕覆寫 " + out)
    summ = open(os.path.join(pilot, "summary.txt")).read()
    rows, invalid = {}, {}
    for s in (EXTRA,) + NEW:
        d = V2_F255 if s == EXTRA else os.path.join(pilot, f"F255_{s}")
        if s != EXTRA and f" F255_{s} rc=0 " not in summ:
            invalid[s] = "未正常結束"; continue
        try:
            f, _ = metrics(d); o, _ = metrics(os.path.join(ref, str(s)))
        except Exception as e:
            invalid[s] = repr(e); continue
        if f["windows"] != 30 or o["windows"] != 30:
            invalid[s] = f"名單缺窗 F255 {f['windows']}／原設定 {o['windows']}"; continue
        rows[s] = {"F255": f, "original": o, "R_ratio": f["R"] / o["R"], "R_ok": f["R"] <= RATIO * o["R"],
                   "serving_ok": f["no_mmw_serving_share"] <= NO_SERV_MAX}
    ok = not invalid and all(rows[s]["R_ok"] and rows[s]["serving_ok"] for s in NEW)
    res = {"rows": rows, "invalid": invalid, "criterion": f"4201–4204 皆 R ≤ {RATIO} × 原設定 且 無 mmWave serving ≤ {NO_SERV_MAX}", "pass": ok}
    json.dump(res, open(out, "w"), indent=1)
    print(f"{'seed':>5} {'R(F255)':>8} {'R(原)':>7} {'比':>6} {'5s換回F':>8} {'5s換回原':>8} {'無mmW F':>8} {'無mmW 原':>8}")
    for s, r in rows.items():
        f, o = r["F255"], r["original"]
        print(f"{s:>5} {f['R']:8.3f} {o['R']:7.3f} {r['R_ratio']:6.3f} {f['return_5s_share']:8.3f} {o['return_5s_share']:8.3f} {f['no_mmw_serving_share']:8.3f} {o['no_mmw_serving_share']:8.3f}")
    print("invalid:", invalid, "\npass:", ok)


if __name__ == "__main__":
    main(*sys.argv[1:])
