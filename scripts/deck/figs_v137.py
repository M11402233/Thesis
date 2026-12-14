# v1.37（2026-12-13，E42 C1）：figs_v131 之圖 1（可信輸入來源）與圖 2（定位結果）改寫錨點說法；資料與幾何不變。
# 以字串替換載入 figs_v131.py 之原始碼後執行（不改原檔），輸出 data/results/phase2/deck_figs_v137/（拒絕覆寫同名檔）。只做圖 1、圖 2。
import os
src = open("scripts/deck/figs_v131.py").read()
src = src.split("# ---------------------------------------------------------------- 圖 3")[0]
R = [
    ('OUT = "data/results/phase2/deck_figs_v131/"', 'OUT = "data/results/phase2/deck_figs_v137/"'),
    ('("LTE anchor eNB (cell 1)  ·  RRC", "trust root by assumption", TEAL,\n         "Anchor UE list (RRC connected)", "No E2 report carries it in this setup.  Here: read\\ndirectly from the ns-3 trace (R9_enb_uemap, cell 1)"',
     '("5G core / CU-CP", "connection state of registered UEs;\\nnot a KPM-reporting RAN node", TEAL,\n         "Connected-UE list (registered UEs)", "No E2 report carries it.  Here: = the registered population\\nin every window (24 seeds); the LTE eNB is not used"'),
    ('("LTE anchor eNB  ·  RRC", "initial access of each UE", TEAL,', '("5G core / CU-CP", "initial access of each UE", TEAL,'),
    ('"Premises (not verified): anchor list, handover events', '"Premises (not verified): connected-UE list, handover events'),
]
for a, b in R:
    assert src.count(a) == 1, a[:50]
    src = src.replace(a, b)
exec(compile(src, "figs_v137", "exec"))
