#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E39 L1：偵測層同條件比較（規格 docs/thesis/E39_E41_framework_validation_spec.md v1 §1.3–§1.5）。
方法：M0（SR 之 S_i，τ_S=4，不校準）、M4 peer 雙側、M5 peer 單側低（1% 門檻，4200–4207）、
      X-L（C3 M8 重訓）、X-A（Alimohammadi-type）、X-R（MARRS-type）、X-R3（S-MARRS 3 窗多數決）。
訓練 4200–4205、校準 4206–4207、判讀 4208–4215。任一檢查失敗即停、不寫結果。
usage: e39_L1.py OUTDIR      （OUTDIR 已存在即拒絕）"""
import collections, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e39_common as C
import torch

OUT = sys.argv[1]
if os.path.exists(OUT):
    sys.exit(f"拒絕覆寫：{OUT} 已存在")
T0 = time.time()
BASE = 20261212
HIDDEN, LAYERS, EPOCHS, BATCH, LR = 64, 2, 25, 256, 1e-3        # X-L、X-A：同 C3 M8
AE_EP, AE_BATCH, AE_LR = 200, 64, 1e-3                          # X-R：原文 200 epochs
AF_DELAY = [0.6, 0.7, 0.8, 0.9, 1.2, 1.3, 1.4, 1.5]
AF_KPI = [1.2, 1.3, 1.4, 1.5]
FIT_GATE = 0.80
SEQ = C.SEQ
SMOKE = os.environ.get("E39_SMOKE") == "1"                       # 冒煙測試：1 epoch、1 個測試 seed；不得寫入 data/results
if SMOKE:
    if os.path.abspath(OUT).startswith(os.path.join(C.ROOT, "data")):
        sys.exit("冒煙測試不得寫入 data/")
    EPOCHS, AE_EP, FIT_GATE = 1, 1, 0.0
    C.TEST[:] = C.TEST[:1]


def log(m):
    print(f"[{time.time() - T0:7.0f} s] {m}", flush=True)


def mad(x):
    x = np.asarray(x); return 1.4826 * (float(np.median(np.abs(x - np.median(x)))) + 1e-9)


# ---------------------------------------------------------------- 載入與檢查
S = {s: C.Seed(s) for s in C.DEV + C.TEST}
log("loaded " + " ".join(f"{s}:{len(S[s].samples)}" for s in S))
if set(C.TRAIN) & set(C.CALIB) or set(C.DEV) & set(C.TEST) or len(C.TEST) != (1 if SMOKE else 8):
    C.stop("E39-S seed 切分")
c3 = json.load(open(os.path.join(C.ROOT, "data", "results", "phase2", "d50ph_C3_v1", "C3.json")))
n_dev = sum(len(S[s].samples) for s in C.DEV)
if n_dev != c3["checks"]["C3-0"]:
    C.stop(f"E39-K0 開發樣本數 {n_dev} ≠ C3 {c3['checks']['C3-0']}")

# 規則方法之尺度與門檻（4200–4207）
ue_vals = np.array([v for s in C.DEV for w, cells in S[s].raw.items() for c, u in cells.items() if c in C.MMW
                    for v in u.values() if v is not None])
sSi = 1.4826 * (float(np.median(np.abs(ue_vals - np.median(ue_vals)))) + 1e-9)
devs = [(d, pm, pl) for s in C.DEV for _, d, pm, pl, _ in S[s].samples]
sl = mad(np.concatenate([np.log(d) - pl for d, pm, pl in devs]))
half = lambda f: np.concatenate([f(d, pm, pl)[len(d) // 2:] for d, pm, pl in devs])
SC = {"M4_peer_log2": lambda o, pm, pl: np.abs(np.log(o) - pl) / sl,
      "M5_peer_log_low": lambda o, pm, pl: -(np.log(o) - pl) / sl}
THR = {k: float(np.quantile(half(f), 0.99)) for k, f in SC.items()}

# E39-K1：M0 於開發 seed 與 d50ph_fusion_v1 註記逐窗相同（M0 尺度須用排除受測 seed 之 7 seed，同 C3）
ANN = os.path.join(C.ROOT, "data", "results", "phase2", "d50ph_fusion_v1")
for ts in C.DEV:
    tr = [s for s in C.DEV if s != ts]
    a = np.array([v for s in tr for w, cells in S[s].raw.items() for c, u in cells.items() if c in C.MMW for v in u.values() if v is not None])
    sc = 1.4826 * (float(np.median(np.abs(a - np.median(a)))) + 1e-9)
    ann = {(x["window"], x["node"]): x["S_i"] for x in json.load(open(os.path.join(ANN, f"annotations_{ts}.json")))}
    for tc, d, pm, pl, idx in S[ts].samples:
        m0 = (np.abs(d - pm) / sc) > C.TAU_S
        ref = np.array([ann.get((w, tc)) == "violated" for w in idx])
        if not np.array_equal(m0, ref):
            C.stop(f"E39-K1 seed {ts} cell {tc}: M0 與註記不同 {int((m0 != ref).sum())} 窗")
log("E39-K0 ✓  E39-K1 ✓")


# ---------------------------------------------------------------- X-L（C3 M8 同設定、新切分）
def xl_feats(o, pl, med, s, sl_):
    st = np.stack([(o - med) / s, (np.log(o) - pl) / sl_], -1).astype(np.float32)
    idx = np.arange(SEQ - 1, len(o))
    return idx, np.stack([st[t - SEQ + 1:t + 1] for t in idx])


trs = [(d, pm, pl) for s in C.TRAIN for _, d, pm, pl, _ in S[s].samples]
cals = [(d, pm, pl) for s in C.CALIB for _, d, pm, pl, _ in S[s].samples]
alltr = np.concatenate([d for d, _, _ in trs])
XL_MED = float(np.median(alltr))
XL_S = 1.4826 * (float(np.median(np.abs(alltr - np.median(alltr)))) + 1e-9)
XL_SL = mad(np.concatenate([np.log(d) - pl for d, pm, pl in trs]))
rng = np.random.default_rng(BASE)
Xs, ys = [], []
for d, pm, pl in trs:
    n = len(d)
    idx, X = xl_feats(d, pl, XL_MED, XL_S, XL_SL); Xs.append(X); ys.append(np.zeros(len(idx), np.float32))
    for af in AF_DELAY:
        for _ in range(3):
            w0 = int(rng.integers(SEQ, n - SEQ)); o = d.copy(); o[w0:] *= af
            idx, X = xl_feats(o, pl, XL_MED, XL_S, XL_SL); Xs.append(X); ys.append((idx >= w0).astype(np.float32))
X, y = np.concatenate(Xs), np.concatenate(ys)
xl = C.fit(C.Clf(2, HIDDEN, LAYERS), X, y, EPOCHS, BATCH, LR, BASE + 1)
p = C.logits(xl, X)
XL_FIT = float(((p[y == 1] > 0).mean() + (p[y == 0] <= 0).mean()) / 2)
hc = np.concatenate([C.logits(xl, xl_feats(d, pl, XL_MED, XL_S, XL_SL)[1])[(xl_feats(d, pl, XL_MED, XL_S, XL_SL)[0] >= len(d) // 2)] for d, pm, pl in cals])
XL_THR = float(np.quantile(hc, 0.99))
log(f"X-L fit {XL_FIT:.3f} thr {XL_THR:.4f} n {len(y)}")
if XL_FIT < FIT_GATE:
    C.stop(f"E39-F X-L fit {XL_FIT:.3f}")


# ---------------------------------------------------------------- X-A（Alimohammadi-type）
REC = {s: {c: S[s].ue_records(c) for c in C.MMW} for s in S}           # {s: {c: {ue: [(w, f5)]}}}
raw_tr = np.array([C.ue_transform(f, 1.0, 1.0) for s in C.TRAIN for c in C.MMW for r in REC[s][c].values() for _, f in r])
XA_MED, XA_SC = C.norm_stats(raw_tr)


def xa_seqs(s, c, mult=None, kpi=None):
    """cell c 之全部 UE 序列：回傳 (結束窗 array, X[n, SEQ, 5])；mult／kpi = 函式 w → 倍數。"""
    ends, Xs_ = [], []
    for ue, r in REC[s][c].items():
        if len(r) < SEQ:
            continue
        F = np.array([C.ue_transform(f, mult(w) if mult else 1.0, kpi(w) if kpi else 1.0) for w, f in r])
        F = ((F - XA_MED) / XA_SC).astype(np.float32)
        ws = [w for w, _ in r]
        for i in range(SEQ - 1, len(r)):
            ends.append(ws[i]); Xs_.append(F[i - SEQ + 1:i + 1])
    if not Xs_:
        return np.zeros(0, int), np.zeros((0, SEQ, 5), np.float32)
    return np.array(ends), np.stack(Xs_)


def step_fn(w0, f):
    return lambda w: f if w >= w0 else 1.0


Xs, ys = [], []
for s in C.TRAIN:
    for c in C.MMW:
        e, X = xa_seqs(s, c)
        if not len(e):
            continue
        Xs.append(X); ys.append(np.zeros(len(e), np.float32))
        lo_, hi_ = int(e.min()) + SEQ, int(e.max()) - SEQ
        if hi_ <= lo_:
            continue
        for af in AF_DELAY:
            w0 = int(rng.integers(lo_, hi_)); e, X = xa_seqs(s, c, mult=step_fn(w0, af))
            Xs.append(X[e >= w0]); ys.append(np.ones(int((e >= w0).sum()), np.float32))
        for af in AF_KPI:
            w0 = int(rng.integers(lo_, hi_)); e, X = xa_seqs(s, c, kpi=step_fn(w0, af))
            Xs.append(X[e >= w0]); ys.append(np.ones(int((e >= w0).sum()), np.float32))
X, y = np.concatenate(Xs), np.concatenate(ys)
log(f"X-A train n {len(y)} pos {int(y.sum())}")
xa = C.fit(C.Clf(5, HIDDEN, LAYERS), X, y, EPOCHS, BATCH, LR, BASE + 2)
p = C.logits(xa, X)
XA_FIT = float(((p[y == 1] > 0).mean() + (p[y == 0] <= 0).mean()) / 2)
del X, y, Xs, ys


def xa_cell_scores(s, c, mult=None, kpi=None):
    """{w: (cell 分數 = UE logit 中位數, [UE logits])}"""
    e, X = xa_seqs(s, c, mult, kpi)
    if not len(e):
        return {}
    lg = C.logits(xa, X)
    by = collections.defaultdict(list)
    for w, v in zip(e, lg):
        by[int(w)].append(float(v))
    return {w: (float(np.median(v)), v) for w, v in by.items()}


cal_cell, cal_rec = [], []
for s in C.CALIB:
    for tc, d, pm, pl, idx in S[s].samples:
        sc = xa_cell_scores(s, tc)
        post = set(idx[len(idx) // 2:])
        cal_cell += [sc[w][0] for w in post if w in sc]
    for c in C.MMW:
        for w, (_, v) in xa_cell_scores(s, c).items():
            cal_rec += v
XA_THR, XA_REC_THR = float(np.quantile(cal_cell, 0.99)), float(np.quantile(cal_rec, 0.99))
log(f"X-A fit {XA_FIT:.3f} thr cell {XA_THR:.4f} rec {XA_REC_THR:.4f}")
if XA_FIT < FIT_GATE:
    C.stop(f"E39-F X-A fit {XA_FIT:.3f}")


# ---------------------------------------------------------------- X-R（MARRS-type）
def base_windows(s, c):
    return [w for w in sorted(S[s].data) if c in S[s].data[w]]


raw1 = np.array([S[s].cell_feat(c, w) for s in C.TRAIN for c in C.MMW for w in base_windows(s, c)])
XR_MED, XR_SC = C.norm_stats(raw1)


def x1(s, c, mult=None, kpi=None):
    ws = base_windows(s, c)
    F = np.array([S[s].cell_feat(c, w, mult(w) if mult else 1.0, kpi(w) if kpi else 1.0) for w in ws]) if ws else np.zeros((0, C.XR_DIM))
    return ws, ((F - XR_MED) / XR_SC).astype(np.float32)


def seqs(F):
    return np.stack([F[i - SEQ + 1:i + 1] for i in range(SEQ - 1, len(F))]) if len(F) >= SEQ else np.zeros((0, SEQ, F.shape[1] if F.ndim == 2 else C.XR_DIM), np.float32)


AE1, AE2 = {}, {}
for c in sorted(C.MMW):
    X = np.concatenate([seqs(x1(s, c)[1]) for s in C.TRAIN])
    AE1[c] = C.fit(C.LstmAE(C.XR_DIM, C.XR_DIM), X, X, AE_EP, AE_BATCH, AE_LR, BASE + 10 + c, loss="mse")
    log(f"X-R AE1 cell {c} n {len(X)}")


def emb_map(s, c, mult=None, kpi=None):
    ws, F = x1(s, c, mult, kpi)
    if len(F) < SEQ:
        return {}, ws, F
    E = C.embeds(AE1[c], seqs(F))
    return {ws[i]: E[i - SEQ + 1] for i in range(SEQ - 1, len(ws))}, ws, F


EMB = {s: {c: emb_map(s, c)[0] for c in C.MMW} for s in S}


def x2_seqs(s, c, own_emb, ws, F):
    """回傳 (結束窗, X2 序列, 目標 X1 序列)；X2(w) = emb_c(w) ⌢ 其他 cell emb 平均（Eq. 3）。"""
    ok = [i for i, w in enumerate(ws) if w in own_emb]
    X2 = {}
    for i in ok:
        w = ws[i]
        oth = [EMB[s][j][w] for j in C.MMW if j != c and w in EMB[s][j]]
        X2[w] = np.concatenate([own_emb[w], np.mean(oth, 0) if oth else np.zeros(16, np.float32)]).astype(np.float32)
    ends, A, B = [], [], []
    for i in range(SEQ - 1, len(ws)):
        win = ws[i - SEQ + 1:i + 1]
        if all(w in X2 for w in win):
            ends.append(ws[i]); A.append(np.stack([X2[w] for w in win])); B.append(F[i - SEQ + 1:i + 1])
    if not ends:
        return np.zeros(0, int), np.zeros((0, SEQ, 32), np.float32), np.zeros((0, SEQ, C.XR_DIM), np.float32)
    return np.array(ends), np.stack(A), np.stack(B)


for c in sorted(C.MMW):
    parts = [x2_seqs(s, c, EMB[s][c], *x1(s, c)) for s in C.TRAIN]
    A = np.concatenate([p[1] for p in parts]); B = np.concatenate([p[2] for p in parts])
    torch.manual_seed(BASE + 30 + c)
    m = C.LstmAE(32, C.XR_DIM)
    # AE<2>：輸入 X2、目標 X1（fit 之 y 即目標）
    AE2[c] = C.fit(m, A, B, AE_EP, AE_BATCH, AE_LR, BASE + 30 + c, loss="mse")
    log(f"X-R AE2 cell {c} n {len(A)}")


def xr_scores(s, c, mult=None, kpi=None):
    own, ws, F = emb_map(s, c, mult, kpi) if (mult or kpi) else (EMB[s][c], *x1(s, c))
    e, A, B = x2_seqs(s, c, own, ws, F)
    return dict(zip(map(int, e), C.recon_err(AE2[c], A, B)))


XR_THR = {}
for c in sorted(C.MMW):
    v = []
    for s in C.CALIB:
        for tc, d, pm, pl, idx in S[s].samples:
            if tc == c:
                sc = xr_scores(s, c)
                v += [sc[w] for w in idx[len(idx) // 2:] if w in sc]
    if not v:
        C.stop(f"X-R cell {c} 無校準分數")
    XR_THR[c] = float(np.quantile(v, 0.99))
log("X-R thr " + " ".join(f"{c}:{XR_THR[c]:.4f}" for c in sorted(XR_THR)))


# ---------------------------------------------------------------- 評估
METHODS = ["M0_SR_Si", "M4_peer_log2", "M5_peer_log_low", "X-L_sup_lstm", "X-A_alimohammadi", "X-R_marrs", "X-R3_smarrs"]


def mult_on(idx, a):
    """idx 位置上之倍數 → 函式 w → 倍數（w 在兩 idx 之間取前一位置之值；早於 idx[0] 為 1）"""
    idx = np.asarray(idx)
    return lambda w: float(a[np.searchsorted(idx, w, side="right") - 1]) if w >= idx[0] else 1.0


def alarms(meth, s, tc, d, pm, pl, idx, a, k):
    o = d * a
    if meth == "M0_SR_Si":
        return (np.abs(o - pm) / sSi) > C.TAU_S
    if meth in SC:
        return SC[meth](o, pm, pl) > THR[meth]
    if meth == "X-L_sup_lstm":
        ii, X = xl_feats(o, pl, XL_MED, XL_S, XL_SL); r = np.zeros(len(o), bool); r[ii] = C.logits(xl, X) > XL_THR; return r
    mf = None if np.all(a == 1) else mult_on(idx, a)
    kf = None if np.all(k == 1) else mult_on(idx, k)
    if meth == "X-A_alimohammadi":
        sc = xa_cell_scores(s, tc, mf, kf)
        return np.array([w in sc and sc[w][0] > XA_THR for w in idx])
    sc = xr_scores(s, tc, mf, kf)
    r = np.array([w in sc and sc[w] > XR_THR[tc] for w in idx])
    if meth == "X-R_marrs":
        return r
    out = np.zeros(len(r), bool)                                       # S-MARRS：最近 3 個有分數之窗多數決
    hist = []
    for i, w in enumerate(idx):
        if w in sc:
            hist.append(r[i]); hist = hist[-3:]
            out[i] = len(hist) == 3 and sum(hist) >= 2
    return out


st = {m: collections.defaultdict(lambda: collections.defaultdict(list)) for m in METHODS}
for s in C.TEST:
    for tc, d, pm, pl, idx in S[s].samples:
        n = len(d); one = np.ones(n)
        atk, t0 = C.attacks(n)
        base = {}
        cache_r = {}
        for meth in METHODS:
            ca = alarms(meth, s, tc, d, pm, pl, idx, one, one)[t0:]
            base[meth] = float(ca.mean())
            st[meth]["clean_fpr"][s].append(base[meth])
        for name, (a, k) in atk.items():
            for meth in METHODS:
                hit = alarms(meth, s, tc, d, pm, pl, idx, a, k)[t0:]
                st[meth][name + "|rate"][s].append(float(hit.mean()))
                st[meth][name + "|lift"][s].append(float(hit.mean()) - base[meth])
                st[meth][name + "|undetected"][s].append(0.0 if hit.any() else 1.0)
    log(f"test seed {s} done")


def agg(by):
    per = {s: float(np.mean(v)) for s, v in by.items() if v}
    allv = [x for v in by.values() for x in v]
    return {"mean": float(np.mean(allv)), "n": len(allv), "seed_min": min(per.values()), "seed_max": max(per.values()), "per_seed": per}


res = {m: {k: agg(by) for k, by in st[m].items()} for m in METHODS}
comparable = {m: 0.005 <= res[m]["clean_fpr"]["mean"] <= 0.02 and m != "M0_SR_Si" for m in METHODS}
os.makedirs(OUT)
mdir = os.path.join(OUT, "models")
os.makedirs(mdir)
torch.save(xl.state_dict(), os.path.join(mdir, "XL.pt"))
torch.save(xa.state_dict(), os.path.join(mdir, "XA.pt"))
for c in C.MMW:
    torch.save(AE1[c].state_dict(), os.path.join(mdir, f"XR_AE1_{c}.pt"))
    torch.save(AE2[c].state_dict(), os.path.join(mdir, f"XR_AE2_{c}.pt"))
json.dump({"spec": "docs/thesis/E39_E41_framework_validation_spec.md v1 §1", "seeds": {"train": C.TRAIN, "calib": C.CALIB, "test": C.TEST},
           "checks": {"E39-K0": n_dev, "E39-K1": "pass", "E39-S": "pass", "fit": {"X-L": XL_FIT, "X-A": XA_FIT}},
           "thresholds": {"M0_scale": sSi, "rule": THR, "X-L": XL_THR, "X-A_cell": XA_THR, "X-A_record": XA_REC_THR, "X-R": XR_THR},
           "norm": {"XL": [XL_MED, XL_S, XL_SL], "XA": [XA_MED.tolist(), XA_SC.tolist()], "XR": [XR_MED.tolist(), XR_SC.tolist()]},
           "comparable": comparable, "results": res, "elapsed_s": round(time.time() - T0, 1)},
          open(os.path.join(OUT, "L1.json"), "w"), indent=1)
log("comparable " + str(comparable))
for m in METHODS:
    r = res[m]
    log(f"{m:18s} FPR {r['clean_fpr']['mean']:.4f} | " + "  ".join(f"{a}:{r[a + '|lift']['mean']:+.3f}" for a in C.attacks(40)[0]))
log("done")
