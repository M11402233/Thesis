#!/usr/bin/env python3
"""arch_paper_c1.py — 期刊稿 Fig. 1（E42 C1 版：拿掉 LTE 錨點作信任根，可信輸入改由核心網／CU-CP 提供）。
沿用 scripts/thesis_figs/arch_formal.py 之幾何與繪圖函式（不改該檔，碩論圖不動），只改下列方塊、邊與圖例；
只寫 paper/ojcoms_draft_v1/figs/fig_architecture.png。示意圖，不讀結果。"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "thesis_figs"))
import arch_formal as A

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "paper", "ojcoms_draft_v1", "figs", "fig_architecture.png")

rep = {
    "feed": ("feed", "box", 368, 300, 178, 70, "Trusted-input feed\n(connection state, handover\nevents, initial attachment)", 10.5, "center"),
    "lte": ("lte", "box", 55, 482, 170, 78, "LTE eNB (cell 1)\npart of the simulated\nEN-DC; not a reference", 10, "center"),
}
A.B = [rep.get(b[0], b) for b in A.B] + [
    ("core", "root", 870, 598, 195, 62, "5G core / CU-CP\nregistration, connection\nstate, handover events", 10, "center")]
A.E = [(e[0], e[1], e[2], e[3], (887, 372), e[5]) if e[0] == "e_oauthRan" else e for e in A.E if e[0] != "e_ranFeed"] + [
    ("e_coreFeed", "dotted", [(870, 629), (858, 629), (858, 412), (457, 412), (457, 370)],
     "assumed trusted; not delivered over E2 today;\nreplayed from ns-3 traces", (464, 426), "left")]
A.LEG = [(k, "Trusted source (assumed)" if k == "root" else lab) for k, lab in A.LEG]

if __name__ == "__main__":
    A.png(OUT)
    print("wrote", OUT)
