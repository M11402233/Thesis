#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""oai_source.py — OAI＋FlexRIC 真實 E2 報告之輸入來源（規格 docs/thesis/OAI_O1_O4_spec.md）。

OAISource 讀 xApp（`xapp_kpm_l2a`，經 tsl.py 加時間戳）之逐筆輸出，聚合成 1 秒窗，
介面同 TraceReplaySource：windows() → (w, {cell: {ue: delay_ms | None}})，另提供 ci_lists。

對應與假設（須於正文揭露）：
- DU → cell：type7_nb3584 → 2、type7_nb3585 → 3（本實驗兩個 DU；無 LTE 錨點）。
- UE 身分 = KPM 報告之 ran_ue_id。本版 KPM v02.03 不攜帶 IMSI。
- 錨點名單（C_i 之參照集合）= 測試台所供之 CU 端 UE 名單（本實驗恆為 {1}）；OAI 之 KPM 不提供此名單。
  故 C_i 在此只檢查「流程能接收參照名單並比較」，不是驗證 C_i 本身。
- 延遲 = DRB.RlcSduDelayDl（μs）/ 1000 → ms；OAI 為最近 100 ms 之平均，語意與本文有效延遲樣本不同。
- 缺報：該 DU 該窗不出現於字典（視為未知，不是 0 個 UE）。
- 缺欄位：delay 缺 → 值為 None；UE 名單缺（整筆報告之 UE 列缺）→ 該 cell 不出現於 ci_lists 之名單。
"""
import os, re, gzip, collections

NODE_CELL = {"type7_nb3584_cudu3584": 2, "type7_nb3585_cudu3584": 3}
ANCHOR_UES = {1}


def _open(p):
    return gzip.open(p, "rt") if p.endswith(".gz") else open(p)


def parse_reports(path):
    """逐筆報告：{t_recv, node, collect, n_ue, ues:[{ran_ue_id, f1ap, fields{name: float}}]}"""
    reps, cur, ue = [], None, None
    for line in _open(path):
        p = line.rstrip("\n").split(" ", 1)
        if len(p) < 2:
            continue
        try:
            t = float(p[0])
        except ValueError:
            continue
        m = p[1]
        if m.startswith("L2A node="):
            d = dict(kv.split("=") for kv in m[4:].split())
            cur = {"t_recv": t, "node": d["node"], "collect": int(d["collectStartTime"]),
                   "now_us": int(d["now_us"]), "n_ue": int(d["n_ue"]), "ues": []}
            reps.append(cur); ue = None
        elif cur is not None:
            mm = re.match(r"\s*UE ID type = gNB-DU, gnb_cu_ue_f1ap = (\d+)", m)
            if mm:
                ue = {"f1ap": int(mm.group(1)), "ran_ue_id": None, "fields": {}}; cur["ues"].append(ue); continue
            mm = re.match(r"\s*ran_ue_id = ([0-9a-fA-F]+)", m)
            if mm and ue is not None:
                ue["ran_ue_id"] = int(mm.group(1), 16); continue
            mm = re.match(r"\s*((?:DRB|RRU)\.\S+) = ([\d.\-]+)", m)
            if mm and ue is not None:
                ue["fields"][mm.group(1)] = float(mm.group(2))
    return reps


class OAISource:
    """schedule：讀入後、判定前之固定缺欄位排程（O-3b）：
    {"drop_delay": {(w, cell), ...}, "drop_ue_list": {(w, cell), ...}}（w 為相對窗號）；None＝不刪。"""

    def __init__(self, path, schedule=None):
        self.reps = parse_reports(path)
        self.schedule = schedule or {}
        self.t0 = min(r["collect"] for r in self.reps) if self.reps else 0
        self.n_reports = len(self.reps)
        self.ci_lists = None
        self._cache = self._build()

    def _build(self):
        by = collections.defaultdict(dict)       # w -> cell -> report（同窗同 DU 取最後一筆）
        for r in self.reps:
            c = NODE_CELL.get(r["node"])
            if c is not None:
                by[r["collect"] - self.t0][c] = r
        drop_d = self.schedule.get("drop_delay", set())
        drop_u = self.schedule.get("drop_ue_list", set())
        wins, ci = [], {}
        last = max(by) if by else -1
        for w in range(0, last + 1):
            cells, mm = {}, {}
            for c, r in sorted(by.get(w, {}).items()):
                if (w, c) in drop_u:                   # 名單缺：整筆 UE 列缺 → cell 視為未報告
                    continue
                ues = {}
                for u in r["ues"]:
                    uid = u["ran_ue_id"] if u["ran_ue_id"] is not None else u["f1ap"]
                    d = u["fields"].get("DRB.RlcSduDelayDl")
                    ues[uid] = None if (d is None or (w, c) in drop_d) else d / 1000.0
                cells[c] = ues
                mm[c] = set(ues)
            wins.append((w, cells))
            ci[w] = (mm, set(ANCHOR_UES))
        self.ci_lists = ci
        return wins

    def windows(self):
        for item in self._cache:
            yield item
