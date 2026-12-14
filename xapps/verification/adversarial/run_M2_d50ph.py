#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_M2_d50ph.py — D-50PH 服務時間（規格 docs/thesis/M2_D50PH_service_time_spec.md）。只量時間，不改任何判定。
V = 融合 v2.1（Δ_A=0）之逐窗版＋P3 准入；L／R = E33 第二階段最終偵測端之當窗決策（decide_pending）。
usage: run_M2_d50ph.py run N | report        N = 1..3；既有紀錄不覆寫"""
import collections, gc, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "residuals")]
OUT = os.path.join(ROOT, "data", "results", "phase2", "m2_d50ph")
MODELS = os.path.join(OUT, "models")
WARMUP, REPEAT = 3, 5

import numpy as np
import torch
import psro as P
import env_kpm_game as E
import rule_baseline as R
import ho_fusion as H
import ho_fusion_v2 as V
import ho_fusion_v21 as W
import zt_kpm_xapp as X
from sb3_contrib import MaskablePPO

G = E.G


def stats(v):
    v = np.asarray(v, float)
    return {"mean": float(v.mean()), "p50": float(np.percentile(v, 50)), "p95": float(np.percentile(v, 95)),
            "p99": float(np.percentile(v, 99)), "max": float(v.max()), "n": int(v.size)}


def anchor_ops(path):
    """錨點事件 → {窗: [(imsi, cell|None)]}（輸入解析，不計時）；建立／失效規則同 W.init_timeline（Δ_A=0）。"""
    T = anchor_ops.T
    last_cmd, ev = {}, []
    for t, e, x, a, b in sorted(W.parse_anchor(path)):
        w = H.align(t, T)
        if e == "CMD_CONNECT":
            last_cmd[x] = a
        elif e == "UE_INIT_ACCESS":
            ev.append((w, x, a if last_cmd.get(x) == a else None))
        elif (e == "CMD_SWITCH" and a == 0) or e == "UE_REMOVED":
            ev.append((w, x, None))
    ev.sort(key=lambda z: (z[0], z[2] is not None))          # 同窗：先失效後建立
    return ev


class Stream:
    """run_seed_v21 之逐窗版：第 k 步只用已到達之資料（換手事件與錨點事件至多到窗 k+1／k）。"""

    def __init__(self, D, scale, base, events, aops):
        self.D, self.scale, self.base = D, scale, base
        self.events, self.aops = events, aops               # events 已排序之 (eid, t, imsi, src, tgt, w)
        self.ei = self.ai = 0
        self.by_ue = collections.defaultdict(list)          # D2 用
        self.ev = collections.defaultdict(list)             # C_i 歸屬用
        self.used = set()
        self.run, self.bnd, self.seen = {}, {}, set()       # D1
        self.init_cur, self.streak = {}, collections.defaultdict(int)

    def step(self, k):
        D = self.D
        while self.ei < len(self.events) and self.events[self.ei][5] <= k + 1:
            eid, t, i, s, g, w = self.events[self.ei]
            self.by_ue[i].append((t, s, g, w, eid)); self.ev[i].append((w, s, g)); self.ei += 1
        serv, prev = D["serv"][k], D["serv"].get(k - 1, {})
        teleports, pending = [], False                      # D2（H.d2_eval 之單窗，policy = now）
        if k:
            conf, ext, rank = {k - 1, k}, {k - 1, k, k + 1}, {k: 0, k - 1: 1, k + 1: 2}
            for i in sorted(set(serv) | set(prev)):
                A, B = prev.get(i), serv.get(i)
                if A is None or B is None or A == B:
                    continue
                evs = [e for e in self.by_ue.get(i, []) if e[4] not in self.used]
                path = H._find_path(evs, A, B, conf, rank)
                if path is None:
                    path = H._find_path(evs, A, B, ext, rank); pending = True
                if path is None:
                    teleports.append({"imsi": i, "from": A, "to": B}); continue
                self.used.update(e[4] for e in path)
        mmrx = D["mmrx"].get(k, set())                      # D1（H.d1_track 之單窗）
        self.seen.update(serv)
        for i in self.seen:
            c = serv.get(i)
            if c is None or i in mmrx:
                self.run[i] = 0; self.bnd.pop(i, None)
            else:
                if not self.run.get(i):
                    self.bnd[i] = prev.get(i) if k > 0 else None
                self.run[i] = self.run.get(i, 0) + 1
        runs = {i: d for i, d in self.run.items() if d > 0}
        binds = {i: self.bnd.get(i) for i in runs}
        mm, anc = D["ci"][k]
        while self.ai < len(self.aops) and self.aops[self.ai][0] <= k:   # 初始歸屬
            _, x, c = self.aops[self.ai]; self.init_cur[x] = c; self.ai += 1
        for x, c in self.init_cur.items():
            if c is not None and x not in anc:
                self.init_cur[x] = None
        init = {x: {k: c} for x, c in self.init_cur.items()}
        located, held, _ = W.ci_scope_v21(mm, anc, self.ev, k, init)
        d2_held = V.d2_scope(teleports, D["ci"][k - 1][1], anc) if k and teleports else set()
        for c in H.MMW:
            self.streak[c] = self.streak[c] + 1 if c in located else 0
        cells = D["si"][k]
        members = {c for c in serv.values() if c is not None}
        sampled = {c for c, u in cells.items() if c in H.MMW and any(v is not None for v in u.values())}
        levels = {}
        for i, dd in runs.items():
            if i not in self.base:
                continue
            med, sig = self.base[i]
            z = abs(dd - med) / sig if sig > 0 else 0.0
            lv = 2 if z >= X.TAU_H_REJECT else (1 if z >= X.TAU_H_WARN else 0)
            if lv:
                levels[i] = (lv, z)
        ann, admitted = [], {}
        for c in sorted(members | sampled | located):
            si = X.verify_si(cells, c, self.scale)[0] if c in cells else "unavailable"
            d1, d1_ev = X.verify_hi_d1_uebound(levels, runs, binds, c)
            d1 = "normal" if d1 is None else d1
            own, rid, _ = X.fuse_detail("conserved", 0, si, "normal", d1, d1_ev, c)
            if c in located:
                verdict, usage, why = ("confirmed" if self.streak[c] >= X.L_C else "suspicious"), "reject", "located"
            elif own == "rejected":
                verdict, usage, why = "confirmed", "reject", rid
            elif c in held or c in d2_held:
                verdict, usage, why = "insufficient", "reject", "hold_timeout_ci" if c in held else "hold_timeout_d2"
            else:
                verdict = {"trusted": "normal", "low-trust": "suspicious", "abstain": "insufficient"}[own]
                usage, why = ("admit" if own == "trusted" else "reject"), rid
            ann.append(dict(window=k, node=c, verdict=verdict, usage=usage, why=why,
                            held=bool(c in held or c in d2_held), own_decision=own,
                            published_at_window=k + 1 if (held or located or pending) else k))
            if usage == "admit" and c in cells:
                admitted[c] = cells[c]                      # P3
        return ann, admitted


def timed_reps(one):
    """one() → (逐窗毫秒, 結果)；暖身後取逐窗中位數"""
    runs = []
    for i in range(WARMUP + REPEAT):
        gc.collect(); gc.disable()
        try:
            lat, res = one()
        finally:
            gc.enable()
        if i >= WARMUP:
            runs.append(lat)
    return np.median(np.array(runs), axis=0), res


def part_V(ds):
    out = {}
    for f, seed in enumerate(ds.files):
        sd = ds.get(seed)
        D = sd.clean.D
        anchor_ops.T = D["T"]
        aops = anchor_ops(os.path.join(os.environ["ZT_HF_ANCHOR"], f"seed{seed}_on", "R12_anchor_events.txt"))
        events = [(eid, t, i, s, g, w) for eid, (t, i, s, g, w) in enumerate(sorted(D["events"]))]
        assert [e[5] for e in events] == sorted(e[5] for e in events)

        def one():
            st, lat, ann = Stream(D, sd.scale, sd.base, events, aops), [], []
            for k in range(sd.n):
                t0 = time.perf_counter_ns()
                a, _ = st.step(k)
                lat.append((time.perf_counter_ns() - t0) / 1e6)
                ann += a
            return lat, ann

        lat, ann = timed_reps(one)
        ref = W.run_seed_v21(D, sd.scale, sd.base, sd.init)           # S-1
        if ann != ref:
            diff = next(((a, b) for a, b in zip(ann, ref) if a != b), (len(ann), len(ref)))
            sys.exit(f"✗ S-1 seed {seed}：逐窗版與 run_seed_v21 不同 {diff}\n停止，不寫結果。")
        out[f] = lat.tolist()
        print(f"  V seed {seed}: S-1 ✓ {len(ann)} 筆相同；mean {lat.mean():.3f} ms  P99 {np.percentile(lat, 99):.3f}", flush=True)
    return out


def make_det(d):
    if d["kind"] == "floor":
        det = E.FloorDetector()
    elif d["kind"] == "rule":
        p = d["pick"]
        det = R.RuleDetector(p["fam"], p["L"], R.INF if p["theta"] is None else p["theta"], p["target"])
    else:
        det = E.LearnedDetector(MaskablePPO.load(d["path"].replace("/home/cindy/zt_dev", MODELS), device="cpu"), d["name"], "TL", True)
    det.name = d["name"]
    return det


def part_det(ds):
    out = []
    for f, seed in enumerate(ds.files):
        sd = ds.get(seed)
        for t in range(3):
            d = os.path.join(MODELS, "e33s2", "out_run", "eval", f"f{f}_t{t}")
            arms = json.load(open(os.path.join(d, "index.json")))["arms"]
            for arm in ("L", "R"):
                for p, desc in arms[arm]["mix"]:
                    det = make_det(desc)

                    def one():
                        sd.clean.d1.clear(); sd.clean._levels.clear()      # 跨回合快取清除
                        ep = G.Episode(sd, None)
                        ep.det_mode, ep.obs_plus = getattr(det, "det_mode", "F"), getattr(det, "obs_plus", False)
                        lat = []
                        while ep.k < sd.n:
                            ep.begin()
                            t0 = time.perf_counter_ns()
                            G.B.decide_pending(ep, det)
                            lat.append((time.perf_counter_ns() - t0) / 1e6)
                            ep.end()
                        return lat, ep

                    lat, ep = timed_reps(one)
                    ref = json.load(open(os.path.join(d, f"{desc['name']}|clean.json")))["counts"]     # S-2
                    keys = ("clean_n", "clean_rej", "clean_nontrust")
                    if any(ep.stats.get(k, 0) != ref.get(k, 0) for k in keys):
                        sys.exit(f"✗ S-2 {arm} f{f} t{t} {desc['name']}：{[(ep.stats.get(k, 0), ref.get(k, 0)) for k in keys]}\n停止，不寫結果。")
                    out.append({"arm": arm, "fold": f, "t": t, "p": p, "name": desc["name"], "kind": desc["kind"], "ms": lat.tolist()})
            print(f"  L/R fold {f} t{t}: S-2 ✓", flush=True)
    return out


def run(n):
    path = os.path.join(OUT, f"run{n}.json")
    if os.path.exists(path):
        sys.exit("紀錄已存在：" + path)
    procs = subprocess.run("pgrep -af 'scenario-three|collect_' | grep -v pgrep || true", shell=True, capture_output=True, text=True).stdout.strip()
    env = {"load1": os.getloadavg()[0], "procs": procs, "affinity": sorted(os.sched_getaffinity(0)), "time": time.strftime("%F %T"),
           "cpu": subprocess.run("lscpu | grep 'Model name'", shell=True, capture_output=True, text=True).stdout.strip(),
           "torch": torch.__version__, "numpy": np.__version__, "python": sys.version.split()[0]}
    if procs or env["load1"] >= 0.3 or len(env["affinity"]) != 1:                  # S-3
        sys.exit(f"✗ S-3 閒置條件不符：{env}\n停止。")
    torch.set_num_threads(1)
    P._W.update(G=G, E=E, ds=G.DataStore())
    ds = P._W["ds"]
    res = {"environment": env, "warmup": WARMUP, "repeat": REPEAT, "V": part_V(ds), "det": part_det(ds)}
    json.dump(res, open(path, "w"))
    print("寫入", path, flush=True)


def report():
    runs = [json.load(open(os.path.join(OUT, f"run{n}.json"))) for n in (1, 2, 3)]
    out = {"spec": "docs/thesis/M2_D50PH_service_time_spec.md", "runs": []}
    for r in runs:
        v = {int(f): np.asarray(x) for f, x in r["V"].items()}
        one = {"V": stats(np.concatenate([v[f] for f in sorted(v)]))}
        for arm in ("L", "R"):
            sel = [d for d in r["det"] if d["arm"] == arm and d["kind"] != "floor"]
            tot = [v[d["fold"]] + np.asarray(d["ms"]) for d in sel]
            one[arm] = {"detectors": len(sel), "decision": stats(np.concatenate([d["ms"] for d in sel])),
                        "V_plus_decision": stats(np.concatenate(tot)),
                        "worst_detector_p99": max(float(np.percentile(x, 99)) for x in tot)}
        out["runs"].append(one)
    json.dump(out, open(os.path.join(OUT, "M2_d50ph.json"), "w"), indent=1)
    for key, get in (("V", lambda x: x["V"]), ("L", lambda x: x["L"]["decision"]), ("R", lambda x: x["R"]["decision"]),
                     ("V+L", lambda x: x["L"]["V_plus_decision"]), ("V+R", lambda x: x["R"]["V_plus_decision"])):
        for m in ("mean", "p95", "p99", "max"):
            vals = [get(x)[m] for x in out["runs"]]
            print(f"{key:4s} {m:4s} {min(vals):8.3f} – {max(vals):8.3f} ms")


if __name__ == "__main__":
    run(int(sys.argv[2])) if sys.argv[1] == "run" else report()
