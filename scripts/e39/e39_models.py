#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E39：由 L1 輸出（models/、L1.json）重建外部偵測器，供 L2／E40／E41 使用。公式與 e39_L1.py 相同；
一致性以 check_l1() 對照 L1.json 之 held-out 乾淨誤報逐 seed 驗證（不同即停）。
攻擊以 cmult = {cell: 函式 w → 延遲倍數} 表示（作用於該 cell 全部 UE 延遲）；kpi 同理（thp／prb）。"""
import collections, json, os
import numpy as np
import torch
import e39_common as C

SEQ = C.SEQ


class Models:
    def __init__(self, l1dir, seeds):
        J = json.load(open(os.path.join(l1dir, "L1.json")))
        self.J = J
        th, nm = J["thresholds"], J["norm"]
        md = os.path.join(l1dir, "models")
        self.xl = C.Clf(2); self.xl.load_state_dict(torch.load(os.path.join(md, "XL.pt"))); self.xl.eval()
        self.xa = C.Clf(5); self.xa.load_state_dict(torch.load(os.path.join(md, "XA.pt"))); self.xa.eval()
        self.ae1, self.ae2 = {}, {}
        for c in C.MMW:
            a = C.LstmAE(C.XR_DIM, C.XR_DIM); a.load_state_dict(torch.load(os.path.join(md, f"XR_AE1_{c}.pt"))); a.eval(); self.ae1[c] = a
            b = C.LstmAE(32, C.XR_DIM); b.load_state_dict(torch.load(os.path.join(md, f"XR_AE2_{c}.pt"))); b.eval(); self.ae2[c] = b
        self.XL_MED, self.XL_S, self.XL_SL = nm["XL"]
        self.XA_MED, self.XA_SC = np.array(nm["XA"][0]), np.array(nm["XA"][1])
        self.XR_MED, self.XR_SC = np.array(nm["XR"][0]), np.array(nm["XR"][1])
        self.XL_THR, self.XA_THR, self.XA_REC = th["X-L"], th["X-A_cell"], th["X-A_record"]
        self.XR_THR = {int(k): v for k, v in th["X-R"].items()}
        self.S = {s: C.Seed(s) for s in seeds}
        self.REC = {s: {c: self.S[s].ue_records(c) for c in C.MMW} for s in seeds}
        self.EMB = {s: {c: self._emb(s, c, {}, {}) for c in C.MMW} for s in seeds}

    # ------------------------------------------------ X-L（每窗：cell 值 = UE 中位數 × 倍數；同儕依攻擊後值）
    def xl_flags(self, s, cmult):
        Sd = self.S[s]
        val = {w: {c: v * (cmult[c](w) if c in cmult else 1.0) for c, v in cv.items()} for w, cv in Sd.data.items()}
        out = {}
        for tc in sorted({c for w in val for c in val[w]}):
            idx = [w for w in sorted(val) if tc in val[w] and len([c for c in val[w] if c != tc]) >= C.MIN_NEIGHBOR]
            if len(idx) < C.MIN_LEN:
                continue
            o = np.array([val[w][tc] for w in idx])
            pl = np.array([np.median(np.log([val[w][c] for c in val[w] if c != tc])) for w in idx])
            st = np.stack([(o - self.XL_MED) / self.XL_S, (np.log(o) - pl) / self.XL_SL], -1).astype(np.float32)
            ii = np.arange(SEQ - 1, len(o))
            if not len(ii):
                continue
            lg = C.logits(self.xl, np.stack([st[t - SEQ + 1:t + 1] for t in ii]))
            for t, v in zip(ii, lg):
                out[(idx[t], tc)] = float(v)
        return {k: v > self.XL_THR for k, v in out.items()}, out

    # ------------------------------------------------ X-A
    def xa_cell(self, s, c, mult=None, kpi=None):
        ends, Xs, ues = [], [], []
        for ue, r in self.REC[s][c].items():
            if len(r) < SEQ:
                continue
            F = np.array([C.ue_transform(f, mult(w) if mult else 1.0, kpi(w) if kpi else 1.0) for w, f in r])
            F = ((F - self.XA_MED) / self.XA_SC).astype(np.float32)
            ws = [w for w, _ in r]
            for i in range(SEQ - 1, len(r)):
                ends.append(ws[i]); Xs.append(F[i - SEQ + 1:i + 1]); ues.append(ue)
        if not Xs:
            return {}
        lg = C.logits(self.xa, np.stack(Xs))
        by = collections.defaultdict(dict)
        for w, u, v in zip(ends, ues, lg):
            by[int(w)][u] = float(v)
        return by                                                   # {w: {ue: logit}}

    def xa_flags(self, s, cmult):
        """回傳 (cell 旗標 {(w, c): bool}, 紀錄丟棄 {(w, c): set(ue)})"""
        cell, drop = {}, {}
        for c in C.MMW:
            for w, u in self.xa_cell(s, c, cmult.get(c)).items():
                cell[(w, c)] = float(np.median(list(u.values()))) > self.XA_THR
                drop[(w, c)] = {x for x, v in u.items() if v > self.XA_REC}
        return cell, drop

    # ------------------------------------------------ X-R
    def _x1(self, s, c, mult, kpi):
        Sd = self.S[s]
        ws = [w for w in sorted(Sd.data) if c in Sd.data[w]]
        F = np.array([Sd.cell_feat(c, w, mult(w) if mult else 1.0, kpi(w) if kpi else 1.0) for w in ws]) if ws else np.zeros((0, C.XR_DIM))
        return ws, ((F - self.XR_MED) / self.XR_SC).astype(np.float32)

    @staticmethod
    def _seqs(F):
        return np.stack([F[i - SEQ + 1:i + 1] for i in range(SEQ - 1, len(F))])

    def _emb(self, s, c, cm, ck):
        ws, F = self._x1(s, c, cm.get(c) if cm else None, ck.get(c) if ck else None)
        if len(F) < SEQ:
            return {}
        E = C.embeds(self.ae1[c], self._seqs(F))
        return {ws[i]: E[i - SEQ + 1] for i in range(SEQ - 1, len(ws))}

    def xr_scores(self, s, cmult, ckpi=None):
        """全部 cell 之 {(w, c): 重建誤差}；受攻擊 cell 之 embedding 依攻擊重算，並進入其他 cell 之 X2。"""
        ckpi = ckpi or {}
        EMB = dict(self.EMB[s])
        for c in set(cmult) | set(ckpi):
            EMB[c] = self._emb(s, c, cmult, ckpi)
        out = {}
        for c in C.MMW:
            ws, F = self._x1(s, c, cmult.get(c), ckpi.get(c))
            own = EMB[c]
            X2 = {}
            for w in ws:
                if w in own:
                    oth = [EMB[j][w] for j in C.MMW if j != c and w in EMB[j]]
                    X2[w] = np.concatenate([own[w], np.mean(oth, 0) if oth else np.zeros(16, np.float32)]).astype(np.float32)
            ends, A, B = [], [], []
            for i in range(SEQ - 1, len(ws)):
                win = ws[i - SEQ + 1:i + 1]
                if all(w in X2 for w in win):
                    ends.append(ws[i]); A.append(np.stack([X2[w] for w in win])); B.append(F[i - SEQ + 1:i + 1])
            if ends:
                for w, e in zip(ends, C.recon_err(self.ae2[c], np.stack(A), np.stack(B))):
                    out[(int(w), c)] = float(e)
        return out

    def xr_flags(self, s, cmult, ckpi=None):
        sc = self.xr_scores(s, cmult, ckpi)
        return {k: v > self.XR_THR[k[1]] for k, v in sc.items()}, sc

    # ------------------------------------------------ 與 L1 一致性（held-out 乾淨，逐 seed 平均誤報）
    def check_l1(self, seeds):
        res = self.J["results"]
        for s in seeds:
            Sd = self.S[s]
            fl = {"X-L_sup_lstm": self.xl_flags(s, {})[0], "X-A_alimohammadi": self.xa_flags(s, {})[0], "X-R_marrs": self.xr_flags(s, {})[0]}
            for m, f in fl.items():
                v = []
                for tc, d, pm, pl, idx in Sd.samples:
                    t0 = len(d) // 2
                    v.append(float(np.mean([bool(f.get((w, tc), False)) for w in idx[t0:]])))
                ref = res[m]["clean_fpr"]["per_seed"][s]
                if abs(float(np.mean(v)) - ref) > 1e-12:
                    C.stop(f"E39-K2 {m} seed {s}: 重建 {np.mean(v)} ≠ L1 {ref}")
        return True
