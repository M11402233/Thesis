#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E40：同機計算開銷（規格 docs/thesis/E39_E41_framework_validation_spec.md v1 §2；條件同 M2_D50PH_service_time_spec §3）。
舊機器 Xeon Silver 4110、閒置（1 分鐘負載 < 0.1 才開始）、taskset -c 2、單執行緒、gc 停用；暖身 3、量測 5 回合取逐窗中位數；整組 3 次。
量（每窗、該窗全部 mmWave cell；輸入解析不計時，特徵計算與推論計時）：
  V      C-ZT 規則驗證＋准入（run_M2_d50ph.Stream，同 M2）
  UR／LP  V ＋ 最終防禦之當窗決策（E33 第二階段 fold f、t0 之 last；fold 7 之 LP 為回退，不列）
  X-L    C3 M8 型監督式 LSTM
  X-A    Alimohammadi-type：該窗全部 UE 序列之 LSTM 推論＋每 cell 中位數
  X-R    Rogue-Cell/MARRS-type：每 cell 特徵 → AE<1> embedding → X2 → AE<2> 重建誤差
檢查：E40-K1 串流版之旗標與 e39_models 批次版逐窗相同（開發 seed 乾淨資料）；S-3 閒置條件。
usage: e40_overhead.py run N L1DIR OUT | report OUT"""
import collections, gc, json, os, subprocess, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
ADV = os.path.join(ROOT, "xapps", "verification", "adversarial")
sys.path[:0] = [HERE, ADV]
os.environ["E39_THREADS"] = "1"
WARMUP, REPEAT = 3, 5
DEV = [str(s) for s in range(4200, 4208)]
FINAL_DIR = os.path.join(ROOT, "data", "results", "phase2", "e39_external", "final_models")
M2_MODELS = os.path.join(ROOT, "data", "results", "phase2", "m2_d50ph", "models")


def stats(v):
    v = np.asarray(v, float)
    return {"mean": float(v.mean()), "p50": float(np.percentile(v, 50)), "p99": float(np.percentile(v, 99)), "max": float(v.max()), "n": int(v.size)}


def timed(one):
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


# ---------------------------------------------------------------- 串流版外部偵測器
class StreamXL:
    def __init__(self, M, s):
        self.M, self.Sd = M, M.S[s]
        self.buf = collections.defaultdict(list)

    def step(self, w):
        import e39_common as C
        M, cv = self.M, self.Sd.data.get(w, {})
        X, cells = [], []
        for tc, v in cv.items():
            peers = [x for c, x in cv.items() if c != tc]
            if len(peers) < C.MIN_NEIGHBOR:
                continue
            pl = float(np.median(np.log(peers)))
            b = self.buf[tc]
            b.append(np.array([(v - M.XL_MED) / M.XL_S, (np.log(v) - pl) / M.XL_SL], np.float32))
            if len(b) >= C.SEQ:
                X.append(np.stack(b[-C.SEQ:])); cells.append(tc)
        if not X:
            return {}
        lg = C.logits(M.xl, np.stack(X))
        return {(w, c): bool(v > M.XL_THR) for c, v in zip(cells, lg)}


class StreamXA:
    def __init__(self, M, s):
        import e39_common as C
        self.M, self.C = M, C
        self.at = collections.defaultdict(list)                     # w → [(c, ue, f5)]
        for c in C.MMW:
            for ue, r in M.REC[s][c].items():
                for w, f in r:
                    self.at[w].append((c, ue, f))
        self.buf = collections.defaultdict(list)

    def step(self, w):
        M, C = self.M, self.C
        X, key = [], []
        for c, ue, f in self.at.get(w, []):
            b = self.buf[(c, ue)]
            b.append(((C.ue_transform(f, 1.0, 1.0) - M.XA_MED) / M.XA_SC).astype(np.float32))
            if len(b) >= C.SEQ:
                X.append(np.stack(b[-C.SEQ:])); key.append(c)
        if not X:
            return {}
        lg = C.logits(M.xa, np.stack(X))
        by = collections.defaultdict(list)
        for c, v in zip(key, lg):
            by[c].append(v)
        return {(w, c): bool(np.median(v) > M.XA_THR) for c, v in by.items()}


class StreamXR:
    def __init__(self, M, s):
        import e39_common as C
        self.M, self.C, self.Sd = M, C, M.S[s]
        self.f1 = collections.defaultdict(list)
        self.emb = collections.defaultdict(dict)
        self.x2 = collections.defaultdict(list)                     # cell → [(w, X2|None)]

    def step(self, w):
        M, C, Sd = self.M, self.C, self.Sd
        cells = [c for c in sorted(C.MMW) if c in Sd.data.get(w, {})]
        for c in cells:
            self.f1[c].append(((Sd.cell_feat(c, w) - M.XR_MED) / M.XR_SC).astype(np.float32))
            if len(self.f1[c]) >= C.SEQ:
                self.emb[c][w] = C.embeds(M.ae1[c], np.stack(self.f1[c][-C.SEQ:])[None])[0]
        out = {}
        for c in cells:
            if w in self.emb[c]:
                oth = [self.emb[j][w] for j in C.MMW if j != c and w in self.emb[j]]
                x2 = np.concatenate([self.emb[c][w], np.mean(oth, 0) if oth else np.zeros(16, np.float32)]).astype(np.float32)
            else:
                x2 = None
            self.x2[c].append(x2)
            last = self.x2[c][-C.SEQ:]
            if len(last) == C.SEQ and all(x is not None for x in last):
                e = C.recon_err(M.ae2[c], np.stack(last)[None], np.stack(self.f1[c][-C.SEQ:])[None])[0]
                out[(w, c)] = bool(e > M.XR_THR[c])
        return out


def run_stream(cls, M, s):
    st = cls(M, s)
    lat, fl = [], {}
    for w in range(300):
        t0 = time.perf_counter_ns()
        r = st.step(w)
        lat.append((time.perf_counter_ns() - t0) / 1e6)
        fl.update(r)
    return lat, fl


def run(n, l1dir, out):
    import torch
    torch.set_num_threads(1)
    path = os.path.join(out, f"run{n}.json")
    if os.path.exists(path):
        sys.exit("紀錄已存在：" + path)
    procs = subprocess.run("pgrep -af 'scenario-three|collect_|e39_L|e41_order' | grep -v pgrep || true", shell=True, capture_output=True, text=True).stdout.strip()
    env = {"load1": os.getloadavg()[0], "procs": procs, "affinity": sorted(os.sched_getaffinity(0)), "time": time.strftime("%F %T"),
           "cpu": subprocess.run("lscpu | grep 'Model name'", shell=True, capture_output=True, text=True).stdout.strip(), "torch": torch.__version__}
    if procs or env["load1"] >= 0.3 or len(env["affinity"]) != 1:
        sys.exit(f"✗ S-3 閒置條件不符：{env}")
    import e39_models as XM
    M = XM.Models(l1dir, DEV)
    res = {"environment": env, "X": {}, "params": {}}
    batch = {s: {"X-L": M.xl_flags(s, {})[0], "X-A": M.xa_flags(s, {})[0], "X-R": M.xr_flags(s, {})[0]} for s in DEV}
    for name, cls in (("X-L", StreamXL), ("X-A", StreamXA), ("X-R", StreamXR)):
        res["X"][name] = {}
        for s in DEV:
            lat, fl = timed(lambda: run_stream(cls, M, s))
            ref = batch[s][name]
            if fl != ref:                                            # E40-K1
                diff = sorted(set(fl.items()) ^ set(ref.items()))[:5]
                sys.exit(f"✗ E40-K1 {name} seed {s}：串流 ≠ 批次 {diff}")
            res["X"][name][s] = lat.tolist()
        print(f"  {name}: E40-K1 ✓", flush=True)
    cnt = lambda m: int(sum(p.numel() for p in m.parameters()))
    res["params"] = {"X-L": cnt(M.xl), "X-A": cnt(M.xa), "X-R": sum(cnt(M.ae1[c]) + cnt(M.ae2[c]) for c in M.ae1)}
    # C-ZT：V、V＋UR、V＋LP（同 M2 之程式與條件；每 fold 之 last）
    import run_M2_d50ph as M2
    P = M2.P
    P._W.update(G=M2.G, E=M2.E, ds=M2.G.DataStore())
    ds = P._W["ds"]
    res["V"] = M2.part_V(ds)
    res["det"] = []
    for f, seed in enumerate(ds.files):
        sd = ds.get(seed)
        idx = json.load(open(os.path.join(M2_MODELS, "e33s2", "out_run", "eval", f"f{f}_t0", "index.json")))
        for arm in ("R", "L"):
            d = dict(idx["arms"][arm]["last"])
            if d["kind"] == "floor":
                continue
            if "path" in d:
                d["path"] = d["path"].replace("/home/cindy/zt_dev", FINAL_DIR)
            det = M2.make_det(d)

            def one():
                sd.clean.d1.clear(); sd.clean._levels.clear()
                ep = M2.G.Episode(sd, None)
                ep.det_mode, ep.obs_plus = getattr(det, "det_mode", "F"), getattr(det, "obs_plus", False)
                lat = []
                while ep.k < sd.n:
                    ep.begin()
                    t0 = time.perf_counter_ns()
                    M2.G.B.decide_pending(ep, det)
                    lat.append((time.perf_counter_ns() - t0) / 1e6)
                    ep.end()
                return lat, ep
            lat, _ = timed(one)
            res["det"].append({"arm": arm, "fold": f, "name": d["name"], "ms": lat.tolist()})
        print(f"  C-ZT fold {f} done", flush=True)
    json.dump(res, open(path, "w"))
    print("寫入", path, flush=True)


def report(out):
    runs = [json.load(open(os.path.join(out, f"run{n}.json"))) for n in (1, 2, 3)]
    rep = {"spec": "E39_E41 §2", "params": runs[0]["params"], "runs": []}
    for r in runs:
        v = {int(f): np.asarray(x) for f, x in r["V"].items()}
        one = {"SR(V)": stats(np.concatenate([v[f] for f in sorted(v)]))}
        for arm, tag in (("R", "UR"), ("L", "LP")):
            sel = [d for d in r["det"] if d["arm"] == arm]
            one[tag + "(V+decision)"] = stats(np.concatenate([v[d["fold"]] + np.asarray(d["ms"]) for d in sel]))
        for x, by in r["X"].items():
            one[x] = stats(np.concatenate([np.asarray(by[s]) for s in sorted(by)]))
        rep["runs"].append(one)
    json.dump(rep, open(os.path.join(out, "E40.json"), "w"), indent=1)
    for k in rep["runs"][0]:
        for m in ("mean", "p99", "max"):
            vals = [x[k][m] for x in rep["runs"]]
            print(f"{k:16s} {m:4s} {min(vals):8.3f} – {max(vals):8.3f} ms")


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(int(sys.argv[2]), sys.argv[3], sys.argv[4])
    else:
        report(sys.argv[2])
