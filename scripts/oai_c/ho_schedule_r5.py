#!/usr/bin/env python3
"""R-5 換手排程（規格 OAI_C_dataset_spec.md §8.2）：自 R_UP 後 START 秒起，每 GAP 秒一次，hub UE 依序輪流（只取每個 DU 之第 1 個 UE，
使每次換手後各 DU 之 UE 數變動不超過 1）。usage: ho_schedule_r5.py N K DUR [START=30] [GAP=20] > ho.txt"""
import sys
N, K, DUR = map(int, sys.argv[1:4])
START = int(sys.argv[4]) if len(sys.argv) > 4 else 30
GAP = int(sys.argv[5]) if len(sys.argv) > 5 else 20
cands = list(range(1, N + 1))                    # hub UE 1..N = 各 DU 之第 1 個 UE
t, i = START, 0
while t <= DUR - 30:
    print(t, cands[i % len(cands)]); t += GAP; i += 1
