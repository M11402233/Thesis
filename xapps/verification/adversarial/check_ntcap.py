#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_ntcap.py — E30 §11（v1.5）乾淨不准入上限之檢查。任一失敗即停（exit 2），不寫結果。
  U1  _eligible：三個存檔之乾淨不准入率高於／等於／低於規則版 → 不選／可選／可選（容許差 0）；容許差 0.02 之邊界。
  U2  未啟用（nt_tol=None）時只看乾淨 rejected，與 v1.4 之「frr > frr_F 即略過」逐項相同。
  U3  （需資料，--data）：_val_score(model=None) 之乾淨不准入率，等於以 G.run_episode 逐 seed、逐 cell 獨立加總之值。
用法：python3 check_ntcap.py            # U1、U2
      ZT_DATASET=d50ph … python3 check_ntcap.py --data [--fold 0]"""
import argparse
import itertools
import sys

import psro as P


def fail(msg):
    print("✗", msg); sys.exit(2)


def unit():
    frr_cap, nt_cap = 0.0, 0.076
    for ntr, want in ((0.10, False), (0.076, True), (0.05, True)):
        if P._eligible(0.0, ntr, frr_cap, nt_cap, 0.0) != want:
            fail(f"U1 nt={ntr} 應為 {want}")
    if P._eligible(0.001, 0.01, frr_cap, nt_cap, 0.0):
        fail("U1 rejected 超過上限仍被選")
    if not P._eligible(0.0, 0.096, frr_cap, nt_cap, 0.02) or P._eligible(0.0, 0.0961, frr_cap, nt_cap, 0.02):
        fail("U1 容許差 0.02 邊界")
    print("✓ U1 三個存檔：高於不選、等於可選、低於可選；rejected 上限保留；容許差邊界")
    for frr, ntr, cap in itertools.product((0.0, 0.004, 0.006), (0.0, 0.5, 1.0), (0.0, 0.005)):
        if P._eligible(frr, ntr, cap, 0.0, None) != (not frr > cap):
            fail(f"U2 frr={frr} cap={cap}")
    print("✓ U2 未啟用時與 v1.4 篩選相同")


def data(fold):
    P._init_worker()
    W = P._W; G, E, ds = W["G"], W["E"], W["ds"]
    test = ds.files[fold]; train = [f for f in ds.files if f != test]
    opps = [P._load({"kind": "scripted", "attack": "drift", "param": 0.01}, fold, "atk")]
    _, frr, ntr = P._val_score("det", None, train, test, opps, [1.0], with_frr=True)
    cn = cnt = cr = 0
    for f in train:
        sd = ds.get(f, test)
        for cell in sd.cells_all:
            ep = G.run_episode(E.new_episode(sd, cell), E.FloorDetector(), opps[0])
            cn += ep.stats["clean_n"]; cnt += ep.stats["clean_nontrust"]; cr += ep.stats["clean_rej"]
    if abs(ntr - cnt / cn) > 1e-12 or abs(frr - cr / cn) > 1e-12:
        fail(f"U3 _val_score {ntr},{frr} ≠ 獨立 {cnt / cn},{cr / cn}")
    print(f"✓ U3 fold {fold}：規則版乾淨不准入 {ntr:.6f}（{cnt}／{cn}），rejected {frr:.6f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--data", action="store_true"); ap.add_argument("--fold", type=int, default=0)
    a = ap.parse_args()
    unit()
    if a.data:
        data(a.fold)
    print("check_ntcap 通過")
