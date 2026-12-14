#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E44：信任狀態之轉移與恢復延遲（規格 docs/thesis/E43_E45_unevaluated_spec.md §2）。
held-out 4208–4215；每個 mmWave cell 輪流為攻擊者；偵測端 SR、URf；攻擊 del1／fab1／×1.5／×0.6／漂移 1 %/s；
k0 = t0 = 150，T ∈ {10, 30}，追蹤 60 窗。與同 seed、同偵測端之乾淨重放逐窗配對。
檢查：E44-K1（k < k0 全部節點判定同乾淨）、E44-K2（k ≥ k0+T 上報值同乾淨）、E44-K3（T 到結尾時重現 E41 計數，seed 4208）。
usage: e44_recovery.py OUTDIR [--workers 3]"""
import argparse, collections, json, multiprocessing as mp, os, sys, time
import common as C

TS, TRACK = (10, 30), 60
_S = {}


class SegAttack:
    """延遲攻擊只在 [k0, k0+T) 生效；漂移自 k0 起算（同 game_core.ScriptedAttack 之式）。"""

    def __init__(self, kind, param, k0, T):
        self.kind, self.param, self.k0, self.T = kind, param, k0, T
        self.name = f"{kind}_{param}_k{k0}_T{T}"

    def multiplier(self, ep):
        k = ep.k
        if k < self.k0 or k >= self.k0 + self.T:
            return None
        return self.param if self.kind == "step" else max(0.05, 1.0 - self.param * (k - self.k0))


def seg_list(G, kind, n, strategy, k0, T):
    class SegList(G.ListScript):
        """名單攻擊只編輯 [k0, k0+T)；其餘同 game_core_hf.ListScript.edit。"""

        def __init__(self):
            super().__init__(kind, n, strategy)
            self.name += f"_k{k0}_T{T}"
            self.list_script = self

        def edit(self, D, j, ev, init):
            import run_D50PH_attacks as A
            import run_D50PH_v2_compare as CC
            import run_D50PH_v21_compare as C21
            wins = range(k0, min(k0 + T, G.N))
            if self.kind == "fab":
                return A.with_lists(D, j, wins, lambda r: CC.fake(self.n)(r, j))[0]
            E = C21.apply(D, j, wins, self.strategy, self.n, ev, False, init)[0]
            return D if E is None else E
    return SegList()


def attacks(G, k0, T):
    return [("del1", seg_list(G, "del", 1, "causal_own", k0, T), None), ("fab1", seg_list(G, "fab", 1, None, k0, T), None),
            ("step_x1.5", None, SegAttack("step", 1.5, k0, T)), ("step_x0.6", None, SegAttack("step", 0.6, k0, T)),
            ("drift_1pct", None, SegAttack("drift", 0.01, k0, T))]


def episode(sd, cell, det, script, atk):
    """同 e41_order.episode，攻擊物件直接傳入。回傳逐窗 (k, fin, pub, rep, truth, present, tam)。"""
    G, E = _S["G"], _S["E"]
    ep = E.new_episode(sd, cell) if cell is not None else G.Episode(sd, None)
    ep.det_mode, ep.obs_plus = getattr(det, "det_mode", "F"), getattr(det, "obs_plus", False)
    if script is not None:
        ep.set_script(script)
    rows = []
    while ep.k < sd.n:
        k = ep.k
        ep.begin(multiplier=None if atk is None else atk.multiplier(ep))
        G.B.decide_pending(ep, det)
        rep, tam = dict(ep.reported), ep.tampered
        present = {c for c, u in ep.cells.items() if c != G.LTE and u}
        pub = ep.view.pub[k]
        ep.end()
        fin = {j: (d, r) for (kk, j), (d, r, _) in ep.final.items() if kk == k}
        rows.append((k, fin, pub, rep, dict(sd.truth[k]), present, tam))
    return rows


def adm(row):
    k, fin, pub, rep, truth, present, tam = row
    return C.E41.admitted((k, fin, pub, rep, truth, present, tam, {}), "strict")


def e41_counts(rows, cell, t0, acc):
    import run_RQ3_decision_replay as R
    for row in rows:
        k, truth, rep = row[0], row[4], row[3]
        if k < t0 or len(truth) < 2:
            continue
        A = adm(row)
        opt = min(truth, key=lambda c: truth[c])
        acc["atk_n"] += 1; acc["atk_adm"] += cell in A
        acc["tam_n"] += bool(row[6]); acc["tam_adm"] += bool(row[6]) and cell in A
        ch = R.decide(rep, A)
        if ch is not None and cell in truth and cell != opt:
            acc["opp"] += 1; acc["lured"] += ch == cell


def rec_delay(att, cln, nodes, e, n):
    """最小 d 使 [e+d, min(e+TRACK, n)) 內 nodes 之判定每窗都同乾淨；None = 追蹤期內未恢復。"""
    end = min(e + TRACK, n)
    mism = [any(att[k][1].get(j, ("-",))[0] != cln[k][1].get(j, ("-",))[0] for j in nodes) for k in range(e, end)]
    last = max((i for i, m in enumerate(mism) if m), default=-1)
    return None if last == len(mism) - 1 else last + 1


def task(job):
    seed, dname = job
    G, ds = _S["G"], _S["ds"]
    sd = ds.get(seed, None)
    t0, n = sd.t0, sd.n
    det = C.E41.dets_for(int(seed) - 4208)[dname]
    cln = episode(sd, None, det, None, None)
    res = []
    for T in TS:
        e = t0 + T
        for name, script, atk in attacks(G, t0, T):
            for cell in sd.cells_all:
                att = episode(sd, cell, det, script, atk)
                for k in range(t0):                          # K1
                    if att[k][1] != cln[k][1]:
                        C.stop(f"E44-K1 {seed} {dname} {name} T{T} cell {cell} 窗 {k}")
                for k in range(e, n):                        # K2
                    if att[k][3] != cln[k][3]:
                        C.stop(f"E44-K2 {seed} {dname} {name} T{T} cell {cell} 窗 {k}")
                dd, dclean = None, None
                for k in range(t0, e):
                    if cell in att[k][1] and att[k][1][cell][0] != "trusted":
                        dd, dclean = k - t0, cln[k][1].get(cell, ("absent",))[0]
                        break
                others = sorted({j for k in range(e, min(e + TRACK, n)) for j in att[k][1]} - {cell})
                oth_mis = sum(att[k][1].get(j, ("-",))[0] != cln[k][1].get(j, ("-",))[0]
                              for k in range(e, min(e + TRACK, n)) for j in others)
                seg = [att[k] for k in range(t0, e)]
                tam = [r for r in seg if r[6]]
                rr = rec_delay(att, cln, [cell], e, n)
                res.append(dict(T=T, attack=name, cell=cell, det_delay=dd, clean_dec_at_det=dclean,
                                rec_delay=rr, rec_rid=None if rr is not None else att[min(e + TRACK, n) - 1][1].get(cell),
                                coll_rec_delay=rec_delay(att, cln, others, e, n), coll_mismatch=oth_mis,
                                tam_n=len(tam), tam_adm=sum(cell in adm(r) for r in tam),
                                late=sum(r[2] > r[0] for r in seg), seg_n=len(seg)))
    k3 = {}
    if seed == "4208":                                       # K3：T 到結尾
        T = n - t0
        for name, script, atk in [a for a in attacks(G, t0, T) if a[0] in ("del1", "step_x0.6")]:
            acc = collections.Counter()
            for cell in sd.cells_all:
                e41_counts(episode(sd, cell, det, script, atk), cell, t0, acc)
            k3[name] = dict(acc)
    return seed, dname, res, k3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"拒絕覆寫：{a.out}")
    T0 = time.time()
    os.makedirs(a.out)
    G, E, ds = C.init()
    _S.update(G=G, E=E, ds=ds)
    jobs = [(s, d) for s in C.HELD for d in ("SR", "URf")]
    out = collections.defaultdict(dict)
    k3 = {}
    with mp.get_context("fork").Pool(a.workers) as pool:
        for s, d, r, k in pool.imap_unordered(task, jobs):
            out[s][d] = r
            if k:
                k3[d] = k
            print(f"{s} {d} done（{time.time() - T0:.0f} s）", flush=True)
    ref = json.load(open(C.E41_JSON))["by_seed"]["4208"]
    for d, cfg in (("SR", "S2_peer"), ("URf", "S4_cotrained")):
        for name in ("del1", "step_x0.6"):
            e = ref[name][cfg]["counts"]
            for key in ("atk_n", "atk_adm", "tam_n", "tam_adm", "opp", "lured"):
                if k3[d][name].get(key, 0) != e.get(key, 0):
                    C.stop(f"E44-K3 {d} {name} {key}：本檔 {k3[d][name].get(key, 0)} vs E41 {e.get(key, 0)}")
    print("E44-K1 ✓  E44-K2 ✓  E44-K3 ✓", flush=True)
    json.dump({"spec": "docs/thesis/E43_E45_unevaluated_spec.md v1 §2", "k0": 150, "T": list(TS), "track": TRACK,
               "checks": {"E44-K1": "pass", "E44-K2": "pass", "E44-K3": "pass"}, "K3_counts": k3, "by_seed": out,
               "elapsed_s": round(time.time() - T0, 1)}, open(os.path.join(a.out, "E44.json"), "w"), indent=1)
    print("done", flush=True)


if __name__ == "__main__":
    main()
