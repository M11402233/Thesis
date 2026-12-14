#!/usr/bin/env python3
"""O-2 學習版補量：凍結之 TL⁺ 存檔（E33 第二階段 L、fold 0、t0，F0 之 step256000）對形狀正確輸入之推論時間。
輸入為合成（零向量與 N(0,1)），**不是 OAI 特徵**；時間不含觀測組成。批次 1、2（OAI 最多 2 個待決節點）。
usage: o2_learned.py <out.json>"""
import os, sys, json, gc, time
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np, torch
torch.set_num_threads(1)
from sb3_contrib import MaskablePPO
ROOT = os.path.expanduser("~/oran-zt-kpm-verification/data/results/phase2/m2_d50ph/models")
d = json.load(open(ROOT + "/e33s2/out_run/eval/f0_t0/index.json"))["arms"]["L"]["mix"][0][1]
path = d["path"].replace("/home/cindy/zt_dev", ROOT)
m = MaskablePPO.load(path, device="cpu")
dim = m.observation_space.shape[0]; na = m.action_space.n
print("model", d["name"], "obs", dim, "actions", na, "load", os.getloadavg())
assert os.getloadavg()[0] < 0.5, "load too high"
rng = np.random.default_rng(0); out = {"model": d["name"], "obs_dim": dim, "n_actions": int(na), "load_start": os.getloadavg()}
for kind in ("zeros", "normal"):
    for b in (1, 2):
        obs = np.zeros((b, dim), np.float32) if kind == "zeros" else rng.standard_normal((b, dim)).astype(np.float32)
        mask = np.ones((b, na), bool)
        for _ in range(200): m.predict(obs, action_masks=mask, deterministic=True)
        lat = []
        gc.collect(); gc.disable()
        for _ in range(5000):
            t0 = time.perf_counter_ns(); m.predict(obs, action_masks=mask, deterministic=True); lat.append((time.perf_counter_ns() - t0) / 1e6)
        gc.enable(); a = np.array(lat)
        out[f"{kind}_b{b}"] = {"mean": float(a.mean()), "p50": float(np.percentile(a, 50)), "p99": float(np.percentile(a, 99)), "max": float(a.max()), "n": len(a)}
        print(kind, b, {k: round(v, 3) for k, v in out[f"{kind}_b{b}"].items() if k != "n"}, flush=True)
out["load_end"] = os.getloadavg(); json.dump(out, open(sys.argv[1], "w"), indent=1)
