#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E39 共用：資料載入、特徵、外部方法（X-A Alimohammadi-type、X-R Rogue-Cell/MARRS-type、X-L = C3 M8）。
規格 docs/thesis/E39_E41_framework_validation_spec.md v1 §1.3／§1.3b。只讀資料，不寫任何既有檔。"""
import collections, csv, gzip, os, sys
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RES = os.path.join(ROOT, "xapps", "verification", "residuals")
sys.path.insert(0, RES)
os.environ["ZT_DELAY_SOURCE"] = "percell_uemed"
os.environ.setdefault("ZT_DATASET", "d50ph")
import percell_source as PS          # noqa: E402
import ho_fusion as H                # noqa: E402
import torch, torch.nn as nn         # noqa: E402

torch.set_num_threads(int(os.environ.get("E39_THREADS", "4")))
torch.use_deterministic_algorithms(True)

DEV_AUX = os.path.join(ROOT, "data", "ues50_ph_r11_seeds")
HO_AUX = os.path.join(ROOT, "data", "ues50_ph_r11_heldout_seeds")
AUX_FMT = "D50PH_ues50_t300_seed{}_aux"
TRAIN = [str(s) for s in range(4200, 4206)]
CALIB = ["4206", "4207"]
DEV = TRAIN + CALIB
TEST = [str(s) for s in range(4208, 4216)]
MMW = set(range(2, 9))
MIN_NEIGHBOR, MIN_LEN, TAU_S = 2, 40, 4.0
SEQ = 10
FLOOR, CAP = 0.5, 2.0
SINR_BINS = (34, 46, 58, 70, 82, 94, 127)


class Stop(Exception):
    pass


def stop(m):
    raise Stop("✗ " + m)


def aux(s):
    return os.path.join(DEV_AUX if s in DEV else HO_AUX, AUX_FMT.format(s))


# ---------------------------------------------------------------- 原始資料
def load_du(a):
    """{(cell, w): {imsi: {thp, prb, tb, buf, sinr}}}；du-cell 報表依出現順序對應第 k 秒（同 prb_reader）。"""
    out = {}
    for c in sorted(MMW):
        with gzip.open(os.path.join(a, f"du-cell-{c}.txt.gz"), "rt") as fh:
            rows = list(csv.DictReader(fh))
        order = {}
        for r in rows:
            order.setdefault(r["timestamp"], len(order))
        for r in rows:
            k = order[r["timestamp"]]
            if k > 299:
                continue
            if int(r["nrCellId"]) != c:
                stop(f"du-cell-{c} 含 nrCellId {r['nrCellId']}")
            bins = np.array([float(r[f"L1M.RS-SINR.Bin{b}.UEID"]) for b in SINR_BINS])
            sinr = float((bins * np.array(SINR_BINS)).sum() / bins.sum()) if bins.sum() > 0 else np.nan
            out.setdefault((c, k), {})[int(r["ueImsiComplete"])] = {
                "thp": float(r["DRB.UEThpDl.UEID"]), "prb": float(r["RRU.PrbUsedDl.UEID"]),
                "tb": float(r["TB.TotNbrDl.1.UEID"]), "buf": float(r["DRB.BufferSize.Qos.UEID"]), "sinr": sinr}
    return out


class Seed:
    def __init__(self, s):
        self.s = s
        a = aux(s)
        self.raw = dict(PS.si_windows(a, max_window=299, eff=True))        # {w: {cell: {ue: delay|None}}}
        D = H.load_seed(a)
        self.lists = {k: {c: set(u) for c, u in D["ci"][k][0].items()} for k in range(len(D["ci"]))}
        self.du = load_du(a)
        self.data = {}
        for w, cells in self.raw.items():
            cv = {c: float(np.median([v for v in u.values() if v is not None])) for c, u in cells.items()
                  if c in MMW and any(v is not None for v in u.values())}
            if cv:
                self.data[w] = cv
        if any(v <= 0 for w in self.data for v in self.data[w].values()):
            stop(f"seed {s} 非正之 cell 值")
        self.samples = []                                                  # 同 C3：(tc, d, pm, pl, idx)
        for tc in sorted({c for w in self.data for c in self.data[w]}):
            idx = [w for w in sorted(self.data) if tc in self.data[w] and len([c for c in self.data[w] if c != tc]) >= MIN_NEIGHBOR]
            if len(idx) < MIN_LEN:
                continue
            d = np.array([self.data[w][tc] for w in idx])
            pm = np.array([np.median([self.data[w][c] for c in self.data[w] if c != tc]) for w in idx])
            pl = np.array([np.median(np.log([self.data[w][c] for c in self.data[w] if c != tc])) for w in idx])
            self.samples.append((tc, d, pm, pl, idx))

    # ---- X-R 之 cell 特徵（11 維）；mult = {w: 延遲倍數}，kpi = {w: thp/prb 倍數}，皆只作用於 cell c
    def cell_feat(self, c, w, mult=1.0, kpi=1.0, cell_val=None):
        v = self.data.get(w, {}).get(c) if cell_val is None else cell_val
        lst = self.lists.get(w, {}).get(c, set())
        prev = self.lists.get(w - 1, {}).get(c, set()) if w > 0 else set()
        ue = self.du.get((c, w), {})
        thp = np.array([x["thp"] for x in ue.values()]) * kpi
        prb = np.array([x["prb"] for x in ue.values()]) * kpi
        sinr = np.array([x["sinr"] for x in ue.values() if not np.isnan(x["sinr"])])
        return np.array([np.log(v * mult) if v else 0.0, np.log1p(thp.sum()) if len(thp) else 0.0,
                         np.log1p(prb.sum()) if len(prb) else 0.0, len(lst), len(lst - prev), len(prev - lst),
                         np.log1p(thp.mean()) if len(thp) else 0.0, np.log1p(thp.std()) if len(thp) else 0.0,
                         sinr.mean() if len(sinr) else 0.0, sinr.std() if len(sinr) else 0.0], float)

    # ---- X-A 之 UE 紀錄（5 維）
    def ue_records(self, c):
        """{ue: [(w, feat5)]}：該 UE 於 cell c 有有效延遲之窗，依時間排序。"""
        out = collections.defaultdict(list)
        for w in sorted(self.raw):
            u = self.raw[w].get(c, {})
            du = self.du.get((c, w), {})
            for x, v in u.items():
                if v is None or v <= 0:
                    continue
                r = du.get(x, {"thp": 0.0, "prb": 0.0, "tb": 0.0, "buf": 0.0})
                out[x].append((w, np.array([np.log(v), r["thp"], r["prb"], r["tb"], r["buf"]], float)))
        return out


def ue_transform(f, mult, kpi):
    """X-A 紀錄特徵 → 模型輸入（未正規化）；mult 作用於延遲、kpi 作用於 thp／prb（Alimohammadi KPI 放大）。"""
    return np.array([f[0] + np.log(mult), np.log1p(f[1] * kpi), np.log1p(f[2] * kpi), np.log1p(f[3]), np.log1p(f[4])])


XR_DIM = 10


# ---------------------------------------------------------------- 模型
class Clf(nn.Module):                     # 同 C3 M8
    def __init__(self, ch, hidden=64, layers=2):
        super().__init__()
        self.lstm = nn.LSTM(ch, hidden, num_layers=layers, batch_first=True)
        self.head = nn.Linear(hidden, 1)

    def forward(self, x):
        h, _ = self.lstm(x)
        return self.head(h[:, -1, :]).squeeze(-1)


class LstmAE(nn.Module):                  # MARRS：LSTM encoder → latent → LSTM decoder → FC
    def __init__(self, din, dout, hidden=64, latent=16):
        super().__init__()
        self.enc = nn.LSTM(din, hidden, batch_first=True)
        self.to_z = nn.Linear(hidden, latent)
        self.dec = nn.LSTM(latent, hidden, batch_first=True)
        self.out = nn.Linear(hidden, dout)

    def embed(self, x):
        h, _ = self.enc(x)
        return self.to_z(h[:, -1, :])

    def forward(self, x):
        z = self.embed(x)
        h, _ = self.dec(z.unsqueeze(1).repeat(1, x.shape[1], 1))
        return self.out(h)


def norm_stats(X):
    X = np.asarray(X, float)
    med = np.median(X, 0)
    mad = 1.4826 * np.median(np.abs(X - med), 0)
    sd = X.std(0)
    sc = np.where(mad > 1e-9, mad, np.where(sd > 1e-9, sd, 1.0))
    return med, sc


def logits(m, X, bs=4096):
    out = []
    with torch.no_grad():
        for i in range(0, len(X), bs):
            out.append(m(torch.from_numpy(np.ascontiguousarray(X[i:i + bs], np.float32))).numpy())
    return np.concatenate(out) if out else np.zeros(0)


def recon_err(ae, Xin, Xtgt, bs=4096):
    out = []
    with torch.no_grad():
        for i in range(0, len(Xin), bs):
            r = ae(torch.from_numpy(np.ascontiguousarray(Xin[i:i + bs], np.float32))).numpy()
            out.append(((r - Xtgt[i:i + bs]) ** 2).mean(axis=(1, 2)))
    return np.concatenate(out) if out else np.zeros(0)


def embeds(ae, X, bs=4096):
    out = []
    with torch.no_grad():
        for i in range(0, len(X), bs):
            out.append(ae.embed(torch.from_numpy(np.ascontiguousarray(X[i:i + bs], np.float32))).numpy())
    return np.concatenate(out) if out else np.zeros((0, 16))


def fit(model, X, y, epochs, batch, lr, seed, loss="bce"):
    torch.manual_seed(seed)
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    Xt = torch.from_numpy(np.ascontiguousarray(X, np.float32))
    yt = torch.from_numpy(np.ascontiguousarray(y, np.float32))
    if loss == "bce":
        pos = float(yt.sum())
        lf = nn.BCEWithLogitsLoss(pos_weight=torch.tensor((len(yt) - pos) / max(pos, 1.0)))
    else:
        lf = nn.MSELoss()
    g = torch.Generator().manual_seed(seed)
    for _ in range(epochs):
        model.train()
        perm = torch.randperm(len(Xt), generator=g)
        for i in range(0, len(perm), batch):
            b = perm[i:i + batch]
            opt.zero_grad()
            lf(model(Xt[b]), yt[b]).backward()
            opt.step()
    model.eval()
    return model


def attacks(n):
    """同 C3：t0 = n // 2；回傳 {名稱: (延遲倍數陣列, KPI 倍數陣列)}，另加 Alimohammadi KPI 放大。"""
    t0 = n // 2
    t = np.arange(n - t0)
    out = {}
    for f in (1.2, 1.3, 1.5, 0.9, 0.8, 0.6):
        a = np.ones(n); a[t0:] = f; out[f"step_x{f}"] = (a, np.ones(n))
    a = np.ones(n); a[t0:] = np.maximum(FLOOR, 1 - 0.01 * t); out["driftDown_0.01"] = (a, np.ones(n))
    a = np.ones(n); a[t0:] = np.minimum(CAP, 1 + 0.01 * t); out["driftUpCap_0.01"] = (a, np.ones(n))
    for f in (1.2, 1.5):
        k = np.ones(n); k[t0:] = f; out[f"kpi_x{f}"] = (np.ones(n), k)
    return out, t0
