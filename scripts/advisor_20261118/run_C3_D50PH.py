#!/usr/bin/env python3
"""C3 on D-50PH (spec docs/thesis/C3_D50PH_spec.md v1; base = C3 v2 of run_C3_comparison.py). Run from the residuals code dir.
usage: ZT_DATASET=d50ph python3 run_C3_D50PH.py ROOT ANNOT_DIR OUT.json"""
import os, sys, glob, json, time, collections, numpy as np
os.environ["ZT_DELAY_SOURCE"] = "percell_uemed"; os.environ.setdefault("ZT_DATASET", "d50ph")
sys.path.insert(0, os.getcwd())
import percell_source as PS
import torch, torch.nn as nn
assert os.environ["ZT_DATASET"] == "d50ph"
MIN_NEIGHBOR, MIN_LEN, TAU_S, MMW = 2, 40, 4.0, set(range(2, 9))
torch.set_num_threads(4); torch.use_deterministic_algorithms(True)
SEQ, HIDDEN, LAYERS, EPOCHS, BATCH, LR = 10, 64, 2, 25, 256, 1e-3
BASE_SEED, FIT_GATE, W_HIST = 20261118, 0.80, 10
K_ON = {"M7": 5, "M8": 3}
AF = {"M7": [1.2, 1.3, 1.4, 1.5], "M8": [0.6, 0.7, 0.8, 0.9, 1.2, 1.3, 1.4, 1.5]}
K_CU, ARL0 = 0.5, 1000
FLOOR, CAP = 0.5, 2.0
ROOT, ANNOT, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
T0 = time.time()

def stop(m):
    print("✗ 檢查失敗：", m, "\n停止，不寫輸出。"); sys.exit(2)

seeds = [str(x) for x in range(4200, 4208)]
RAW, data = {}, {}
for s_ in seeds:
    RAW[s_] = dict(PS.si_windows(os.path.join(ROOT, f"D50PH_ues50_t300_seed{s_}_aux"), max_window=299, eff=True))
    data[s_] = {}
    for w, cells in RAW[s_].items():
        cv = {c: float(np.median([v for v in u.values() if v is not None])) for c, u in cells.items()
              if c in MMW and any(v is not None for v in u.values())}
        if cv: data[s_][w] = cv
    if any(v <= 0 for w in data[s_] for v in data[s_][w].values()): print("✗ 非正之 cell 值（log 不可用）"); sys.exit(2)
def ue_scale(tr):  # 原始 S_i 之尺度（同 ho_fusion）
    a = np.array([v for s_ in tr for w, cells in RAW[s_].items() for c, u in cells.items() if c in MMW for v in u.values() if v is not None])
    return 1.4826 * (float(np.median(np.abs(a - np.median(a)))) + 1e-9)
def cell_scale(tr):  # 同 E9.global_scale（cell 值）
    a = np.array([v for s_ in tr for w in data[s_] for v in data[s_][w].values()])
    return 1.4826 * (float(np.median(np.abs(a - np.median(a)))) + 1e-9)

def samples(Wd):
    cells = sorted({c for w in Wd for c in Wd[w]})
    for tc in cells:
        idx = [w for w in sorted(Wd) if tc in Wd[w] and len([c for c in Wd[w] if c != tc]) >= MIN_NEIGHBOR]
        if len(idx) < MIN_LEN: continue
        d = np.array([Wd[w][tc] for w in idx]); pm = np.array([np.median([Wd[w][c] for c in Wd[w] if c != tc]) for w in idx])
        pl = np.array([np.median(np.log([Wd[w][c] for c in Wd[w] if c != tc])) for w in idx])
        yield tc, d, pm, pl, idx
SM = {s: list(samples(data[s])) for s in seeds}
N_SAMPLES = sum(len(v) for v in SM.values())
if len(seeds) != 8 or N_SAMPLES == 0: stop(f"C3-0 seeds {len(seeds)} samples {N_SAMPLES}")
print(f"C3-0: 8 seed, {N_SAMPLES} samples", flush=True)
SMX = {s: [(tc, d, pm, pl) for tc, d, pm, pl, _ in v] for s, v in SM.items()}
IDX = {(s, tc): idx for s, v in SM.items() for tc, _, _, _, idx in v}
SM = SMX

def mad(x): x = np.asarray(x); return 1.4826 * (float(np.median(np.abs(x - np.median(x)))) + 1e-9)

def attacks(d):
    n = len(d); t0 = n // 2; t = np.arange(n - t0); out = {}
    for f in (1.2, 1.3, 1.5, 0.9, 0.8, 0.6):
        fac = np.ones(n); fac[t0:] = f; out[f"step_x{f}"] = fac
    fac = np.ones(n); fac[t0:] = np.maximum(FLOOR, 1 - 0.01 * t); out["driftDown_0.01"] = fac
    fac = np.ones(n); fac[t0:] = np.minimum(CAP, 1 + 0.01 * t); out["driftUpCap_0.01"] = fac
    return out, t0

def selfref(o):
    r = np.full(len(o), np.nan)
    for t in range(W_HIST, len(o)): r[t] = o[t] - np.median(o[t - W_HIST:t])
    return r

def cusum(z, h, side):
    s = 0.0; al = np.zeros(len(z), bool)
    for t, x in enumerate(z):
        s = max(0.0, s + (x if side == "up" else -x) - K_CU)
        if s > h: al[t] = True; s = 0.0
    return al

def calib_cusum(zs, side):
    lo, hi = 0.0, 200.0
    for _ in range(40):
        mid = (lo + hi) / 2
        n = sum(len(z) for z in zs); m = sum(int(cusum(z, mid, side).sum()) for z in zs)
        if (n / m if m else float("inf")) < ARL0: lo = mid
        else: hi = mid
    return hi

class Clf(nn.Module):
    def __init__(self, ch):
        super().__init__(); self.lstm = nn.LSTM(ch, HIDDEN, num_layers=LAYERS, batch_first=True); self.head = nn.Linear(HIDDEN, 1)
    def forward(self, x):
        h, _ = self.lstm(x); return self.head(h[:, -1, :]).squeeze(-1)

def feats(o, pl, med, s, sl, ch):
    lv = (o - med) / s
    chans = [lv] if ch == 1 else [lv, (np.log(o) - pl) / sl]
    st = np.stack(chans, -1).astype(np.float32)
    idx = np.arange(SEQ - 1, len(o))
    return idx, np.stack([st[t - SEQ + 1:t + 1] for t in idx])

def predict(m, X):
    with torch.no_grad():
        return torch.sigmoid(m(torch.from_numpy(X))).numpy()

def predict_logit(m, X):  # v2: threshold on logits (sigmoid saturates to 1.0 in float32 -> ties, v1 thr = 1.0)
    with torch.no_grad():
        return m(torch.from_numpy(X)).numpy()

def train_lstm(tag, trs, cals, med, s, sl, seed):
    ch = 1 if tag == "M7" else 2
    rng = np.random.default_rng(seed)
    Xs, ys, cal = [], [], []
    for d, pm, pl in trs:
        n = len(d)
        idx, X = feats(d, pl, med, s, sl, ch); Xs.append(X); ys.append(np.zeros(len(idx), np.float32)); cal.append(X[idx >= n // 2])
        for af in AF[tag]:
            for _ in range(K_ON[tag]):
                w0 = int(rng.integers(SEQ, n - SEQ)); o = d.copy(); o[w0:] *= af
                idx, X = feats(o, pl, med, s, sl, ch); Xs.append(X); ys.append((idx >= w0).astype(np.float32))
    X = np.concatenate(Xs); y = np.concatenate(ys)
    torch.manual_seed(seed); m = Clf(ch)
    opt = torch.optim.Adam(m.parameters(), lr=LR)
    pos = float(y.sum()); lossf = nn.BCEWithLogitsLoss(pos_weight=torch.tensor((len(y) - pos) / max(pos, 1.0)))
    Xt, yt = torch.from_numpy(X), torch.from_numpy(y); g = torch.Generator().manual_seed(seed)
    for _ in range(EPOCHS):
        perm = torch.randperm(len(yt), generator=g); m.train()
        for i in range(0, len(perm), BATCH):
            b = perm[i:i + BATCH]; opt.zero_grad(); lossf(m(Xt[b]), yt[b]).backward(); opt.step()
    m.eval(); p = predict(m, X)
    tpr = float((p[y == 1] > 0.5).mean()); tnr = float((p[y == 0] <= 0.5).mean())
    thr_tr = float(np.quantile(predict_logit(m, np.concatenate(cal)), 0.99))
    hc = []
    for d, pm, pl in cals:
        idx, X = feats(d, pl, med, s, sl, ch); hc.append(predict_logit(m, X[idx >= len(d) // 2]))
    hcc = np.concatenate(hc); thr = float(np.quantile(hcc, 0.99))
    sat32 = float((torch.sigmoid(torch.from_numpy(hcc)).numpy() >= 1.0).mean())
    return m, thr, {"balanced_acc": (tpr + tnr) / 2, "tpr": tpr, "tnr": tnr, "n_train": int(len(y)), "thr_1pct_heldout": thr, "thr_1pct_trainfit_v0_logit": thr_tr, "thr_space": "logit", "cal_frac_sigmoid_saturated_f32": sat32, "cal_frac_logit_gt0": float((hcc > 0).mean()), "n_cal_windows": int(sum(len(x) for x in hc))}

METHODS = ["M0_Si_original", "M1_range", "M2_selfref", "M3_peer_lin", "M4_peer_log2", "M5_peer_log_low", "M6_cusum_low", "M6_cusum_up", "M7_prior_lstm", "M8_sup_lstm"]
st = {m: collections.defaultdict(lambda: collections.defaultdict(list)) for m in METHODS}
folds = {}
for fi, ts in enumerate(seeds):
    tr = [s for s in seeds if s != ts]; trs = [(d, pm, pl) for s in tr for _, d, pm, pl in SM[s]]
    sSi = ue_scale(tr)
    lgraw = np.concatenate([np.log(d) - pl for d, pm, pl in trs]); sl = mad(lgraw)
    sT = mad(np.concatenate([selfref(d)[W_HIST:] for d, _, _ in trs]))
    alld = np.concatenate([d for d, _, _ in trs]); lo, hi = float(alld.min()), float(alld.max())
    med = float(np.median(alld))
    def half(f): return np.concatenate([f(d, pm, pl)[len(d) // 2:] for d, pm, pl in trs])
    scorers = {
        "M2_selfref": lambda o, pm, pl: np.abs(selfref(o)) / sT,
        "M3_peer_lin": lambda o, pm, pl: np.abs(o - pm) / sSi,
        "M4_peer_log2": lambda o, pm, pl: np.abs(np.log(o) - pl) / sl,
        "M5_peer_log_low": lambda o, pm, pl: -(np.log(o) - pl) / sl}
    thr = {k: float(np.nanquantile(half(f), 0.99)) for k, f in scorers.items()}
    zc = [(np.log(d) - pl) / sl for d, pm, pl in trs]
    h = {"low": calib_cusum(zc, "low"), "up": calib_cusum(zc, "up")}
    cs = seeds[(fi + 1) % len(seeds)]
    tr_l = [s for s in tr if s != cs]
    # C3-S：資料分離
    if ts in tr or cs in tr_l or cs == ts or ts in tr_l or len(tr_l) != 6: stop(f"C3-S fold {ts}: tr={tr} tr_l={tr_l} cs={cs}")
    trs_l = [(d, pm, pl) for s in tr_l for _, d, pm, pl in SM[s]]
    cals = [(d, pm, pl) for _, d, pm, pl in SM[cs]]
    all_l = np.concatenate([d for d, _, _ in trs_l]); med_l = float(np.median(all_l)); sV0_l = cell_scale(tr_l)   # 只用 6 個訓練 seed
    models = {}
    for tag in ("M7", "M8"):
        t1 = time.time(); models[tag] = train_lstm(tag, trs_l, cals, med_l, sV0_l, sl, BASE_SEED + 1000 * fi + (0 if tag == "M7" else 1))
        print(f"  fold {ts} {tag}: fit {models[tag][2]['balanced_acc']:.3f}  thr {models[tag][1]:.4f}  ({time.time() - t1:.0f} s)", flush=True)
    folds[ts] = {"range": [lo, hi], "thr": thr, "cusum_h": h, "scales": {"Si": sSi, "lstm_cell": sV0_l, "lstm_med": med_l, "log": sl, "selfref": sT},
                 "fit": {t: models[t][2] for t in models}, "lstm_cal_seed": cs, "train_seeds": tr, "lstm_train_seeds": tr_l}

    def alarms(meth, o, pm, pl):
        if meth == "M0_Si_original": return (np.abs(o - pm) / sSi) > TAU_S
        if meth == "M1_range": return (o < lo) | (o > hi)
        if meth in scorers: z = scorers[meth](o, pm, pl); return np.nan_to_num(z, nan=-np.inf) > thr[meth]
        if meth.startswith("M6"): return cusum((np.log(o) - pl) / sl, h["low" if meth.endswith("low") else "up"], "low" if meth.endswith("low") else "up")
        tag = meth[:2]; m, th, _ = models[tag]
        idx, X = feats(o, pl, med_l, sV0_l, sl, 1 if tag == "M7" else 2)
        a = np.zeros(len(o), bool); a[idx] = predict_logit(m, X) > th; return a
    ann = {(a["window"], a["node"]): a["S_i"] for a in json.load(open(os.path.join(ANNOT, f"annotations_{ts}.json")))}
    for tc, d, pm, pl in SM[ts]:
        m0 = alarms("M0_Si_original", d, pm, pl)
        ref = np.array([ann.get((w, tc)) == "violated" for w in IDX[(ts, tc)]])
        if not np.array_equal(m0, ref): stop(f"C3-K seed {ts} cell {tc}: M0 與 d50ph_fusion_v1 之 S_i 不同（{int((m0 != ref).sum())} 窗）")
        n = len(d); t0 = n // 2; cache = {}
        for meth in METHODS:
            ca = alarms(meth, d, pm, pl)[t0:]
            st[meth]["clean_fpr"][ts].append(float(ca.mean())); st[meth]["clean_any"][ts].append(float(ca.any()))
            cache[meth] = float(ca.mean())
            if meth.startswith("M6"): st[meth]["clean_alarms"][ts].append((int(alarms(meth, d, pm, pl).sum()), n))
        atk, t0 = attacks(d)
        for name, fac in atk.items():
            o = d * fac
            for meth in METHODS:
                hit = alarms(meth, o, pm, pl)[t0:]
                st[meth][name + "|rate"][ts].append(float(hit.mean())); st[meth][name + "|lift"][ts].append(float(hit.mean()) - cache[meth])
                st[meth][name + "|undetected"][ts].append(0.0 if hit.any() else 1.0)
                if hit.any(): st[meth][name + "|delay"][ts].append(float(np.argmax(hit)))
    print(f"fold {ts} done ({time.time() - T0:.0f} s)", flush=True)

def agg(by):
    allv = [x for l in by.values() for x in l]; per = {s: float(np.mean(l)) for s, l in by.items() if l}
    return {"mean": float(np.mean(allv)) if allv else None, "median": float(np.median(allv)) if allv else None, "n": len(allv),
            "seed_min": min(per.values()) if per else None, "seed_max": max(per.values()) if per else None}
PER_SEED = {}
res = {}
for meth in METHODS:
    res[meth] = {}
    for k, by in st[meth].items():
        if k == "clean_alarms":
            a = sum(x for l in by.values() for x, _ in l); n = sum(y for l in by.values() for _, y in l)
            res[meth]["ARL0_test"] = n / a if a else None
        else:
            res[meth][k] = agg(by)
            PER_SEED.setdefault(meth, {})[k] = {s_: [float(x) for x in l] for s_, l in by.items()}   # v1b：只增加輸出
comparable = {m: (0.005 <= res[m]["clean_fpr"]["mean"] <= 0.02) and m not in ("M0_Si_original", "M1_range", "M6_cusum_low", "M6_cusum_up") for m in METHODS}
gate = {t: all(folds[s]["fit"][t]["balanced_acc"] >= FIT_GATE for s in seeds) for t in ("M7", "M8")}
json.dump({"spec": "docs/thesis/C3_D50PH_spec.md v1", "checks": {"C3-0": N_SAMPLES, "C3-S": "pass", "C3-K": "pass", "C3-2_fit_gate": gate}, "comparable": comparable,
           "config": {"SEQ": SEQ, "HIDDEN": HIDDEN, "LAYERS": LAYERS, "EPOCHS": EPOCHS, "K_ON": K_ON, "AF": AF, "ARL0": ARL0, "K_CU": K_CU},
           "folds": folds, "results": res, "per_seed_samples": PER_SEED, "elapsed_s": round(time.time() - T0, 1)}, open(OUT, "w"), indent=1)
print("C3-S ✓  C3-K ✓  C3-2 fit gate:", gate, " comparable:", comparable)
for meth in METHODS:
    r = res[meth]
    print(f"{meth:16s} FPR {r['clean_fpr']['mean']:.4f} [{r['clean_fpr']['seed_min']:.4f},{r['clean_fpr']['seed_max']:.4f}]" + (f" ARL0 {r.get('ARL0_test')}" if 'ARL0_test' in r else "") + " | " +
          "  ".join(f"{a.replace('step_','').replace('drift','d')}: {r[a+'|rate']['mean']:.3f}/{r[a+'|undetected']['mean']:.2f}/{r[a+'|delay']['median'] if r.get(a+'|delay', {}).get('n') else '-'}" for a in attacks(np.ones(10))[0]))
print(f"寫入 {OUT}（{time.time() - T0:.0f} s）")
