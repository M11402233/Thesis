#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""e33_stage1.py — E33 第一階段：情境切換後之恢復資料量（docs/thesis/E33_adaptation_spec.md v1）。
匯入 psro／defender_pair／rule_baseline，不改既有檔。五族規則與不規則攻擊以本行程內覆寫模組屬性接入（setup()）。
usage（環境同 E31）:
  e33_stage1.py check  OUT --e31 DIR --e32 DIR [--workers 12]   檢查 K-1–K-6（任一失敗即停）
  e33_stage1.py timing OUT --e31 DIR --e32 DIR [--workers 12]   12 個正式規模工作；只記時間
  e33_stage1.py run    OUT --e31 DIR --e32 DIR [--workers 12]   第一階段（可續跑）
  e33_stage1.py report OUT                                      依 §4 彙整"""
import argparse, collections, hashlib, json, multiprocessing as mp, os, random, statistics, sys, time

import numpy as np
import psro as P
import defender_pair as D
import rule_baseline as R

SCEN = {"S1": ("step", 1.5), "S2": ("step", 0.7), "S3": ("irr", "down"), "S4": ("irr", "up")}
LEVELS = (30, 150, 300, 600, 1200, 2400, 6300)
ORDERS, TSEEDS, FOLDS = (0, 1, 2), (0, 1, 2), range(8)
SCRATCH_W = (1200, 6300)
CAP, EVERY, ETA = 204800, 20480, 0.05
FAMS5 = ("R-down", "R-two", "R-level", "R-up", "R-level-up")
POST = 150                                                   # 每個回放於注入起點後之窗數
CPU_ORDER = [2, 4, 6, 8, 10, 12, 14, 3, 5, 7, 9, 11]
FLOOR_MB = 4000
TARGET_MIN, TARGET_FRAC = 50.0, 0.8
SWITCH_AT, SWITCH_UP = 60, 1.5                               # §5
CFG = {}


def stop(msg):
    raise RuntimeError("✗ " + msg)


# ---------------------------------------------------------------------------- 接入
def window_value(vals, fam):
    m, v = (0, 1) if fam.startswith("R-level") else (2, 3)
    xs = [p[v] for p in vals if p is not None and p[m]]
    return float(np.median(xs)) if xs else None


def holds(x, fam, theta):
    if x is None:
        return False
    if fam == "R-two":
        return abs(x) >= theta
    return x >= theta if fam.endswith("up") else x <= -theta


def setup(e31=None, e32=None):
    """每個行程一次：五族條件、不規則攻擊"""
    P._init_worker()
    P.DET_KEYS = ("det_R_all", "det_n_all")
    G = P._W["G"]
    R.FAMS = FAMS5
    R.CONDS = [("none", 1, R.INF)] + [(f, L, th) for f in FAMS5 for L in R.L_SET for th in R.THETAS]
    R.window_value, R.holds = window_value, holds
    if not getattr(G, "_e33", False):
        import attack_generators as AG
        base = G.ScriptedAttack

        class Attack(base):
            """kind = irr：E29 單節點不規則排程（r = 0，起點 = t0）；其餘同原腳本攻擊"""
            _s = {}

            def multiplier(self, ep):
                if self.kind == "switch":                     # §5：漂移至 t0+SWITCH_AT，之後 ×param
                    k, t0 = ep.k, ep.sd.t0
                    if k < t0:
                        return None
                    return max(0.05, 1.0 - 0.01 * (k - t0)) if k < t0 + SWITCH_AT else self.param
                if self.kind != "irr":
                    return super().multiplier(ep)
                if ep.k < ep.sd.t0:
                    return None
                key = (ep.sd.seed, ep.atk, self.param)
                if key not in self._s:
                    rng = AG.rng_for(ep.sd.seed, ep.atk, 0, self.param, "single")
                    self._s[key] = AG.onoff_schedule(rng, self.param, ep.sd.t0, ep.sd.n)[0]
                return float(self._s[key][ep.k])
        G.ScriptedAttack, G._e33 = Attack, True
    if e31:
        CFG["e31"] = e31
        CFG["e31sel"] = {(s["t"], s["fold"]): s for s in json.load(open(os.path.join(e31, "selection.json"))) if s["arm"] == "C-TLp"}
    if e32:
        CFG["e32"] = json.load(open(os.path.join(e32, "eval.json")))


def init(counter, e31, e32):
    if counter is not None:
        with counter.get_lock():
            i = counter.value
            counter.value += 1
        os.sched_setaffinity(0, {CPU_ORDER[i % len(CPU_ORDER)]})
    open("/proc/self/oom_score_adj", "w").write("800")
    setup(e31, e32)


# ---------------------------------------------------------------------------- 資料串與回放
def stream(fold, order):
    """[(seed, cell, 起始窗累計)]：6 訓練 seed × 7 cell 之固定順序（各 fold 相同排列）"""
    tr, _, held = D.split(fold)
    ds = P._W["ds"]
    cells = [ds.get(s, held).cells_all for s in tr]
    assert all(len(c) == 7 for c in cells), [len(c) for c in cells]
    pairs = [(i, c) for i in range(6) for c in range(7)]
    random.Random(f"E33|{order}").shuffle(pairs)
    return [(tr[i], cells[i][c]) for i, c in pairs]


def prefix(fold, order, W):
    """前 W 窗 → [(seed, cell, m)]；m = 該回放自 t0 起取用之窗數"""
    out, left = [], W
    for s, c in stream(fold, order):
        if left <= 0:
            break
        m = min(POST, left)
        out.append((s, c, m))
        left -= m
    assert left <= 0
    return out


def play(det, sd, cell, atk, stop_k):
    """同 defender_pair.episode，另回傳 k ≥ t0 部分之計數"""
    G, E = P._W["G"], P._W["E"]
    ep = E.new_episode(sd, cell)
    ep.det_mode, ep.obs_plus = getattr(det, "det_mode", "F"), getattr(det, "obs_plus", False)
    at0 = None
    while ep.k < stop_k:
        if ep.k == sd.t0:
            at0 = dict(ep.stats)
        ep.begin(multiplier=atk.multiplier(ep))
        G.B.decide_pending(ep, det)
        ep.end()
    return {k: v - at0.get(k, 0) for k, v in ep.stats.items()}


def window_counts(det, ctx, held, spec):
    """資料串前綴上之計數（只計 t0 起之取用窗）"""
    G, ds = P._W["G"], P._W["ds"]
    atk = G.ScriptedAttack(*spec)
    tot = collections.Counter()
    for s, c, m in ctx:
        sd = ds.get(s, held)
        for k, v in play(det, sd, c, atk, sd.t0 + m).items():
            tot[k] += v
    return tot


def held_counts(det, held, spec, per_k=False):
    """同 defender_pair.counts（評估口徑 get(held, None)），另回傳注入起點後之計數；per_k 時逐秒計數（§5）"""
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    sd = ds.get(held, None)
    atk = G.ScriptedAttack(*spec)
    tot, post, nav, byk = collections.Counter(), collections.Counter(), collections.Counter(), {}
    for cell in sd.cells_all:
        ep = E.new_episode(sd, cell)
        ep.det_mode, ep.obs_plus = getattr(det, "det_mode", "F"), getattr(det, "obs_plus", False)
        at0 = None
        while ep.k < sd.n:
            k = ep.k
            if k == sd.t0:
                at0 = dict(ep.stats)
            before = dict(ep.stats) if per_k else None
            ep.begin(multiplier=atk.multiplier(ep))
            G.B.decide_pending(ep, det)
            ep.end()
            if per_k:
                row = byk.setdefault(k, collections.Counter())
                for a in ("tam_n", "tam_nontrust", "clean_n", "clean_nontrust", "clean_rej"):
                    row[a] += ep.stats.get(a, 0) - before.get(a, 0)
            ch, _, reg, _, decs = ep.last_steer
            h = "post" if k >= sd.t0 else "pre"
            nav[h + "_win"] += 1
            nav[h + "_noadm"] += not any(decs[j] == "trusted" for j in sd.nodes[k])
            if ch is not None and not np.isnan(reg):
                nav[h + "_choice"] += 1; nav[h + "_regret"] += reg
        for a, v in ep.stats.items():
            tot[a] += v
            post[a] += v - at0.get(a, 0)
    res = {"counts": dict(tot), "steer": dict(nav), "post_counts": dict(post)}
    if per_k:
        res["per_k"] = {str(k): dict(v) for k, v in sorted(byk.items())}
    return res


def rates4(c):
    g = lambda a: c.get(a, 0) / c["det_n_all" if a == "det_R_all" else a.split("_")[0] + "_n"] if c.get("det_n_all" if a == "det_R_all" else a.split("_")[0] + "_n") else 0.0
    return {"score": g("det_R_all"), "clean_rej": g("clean_rej"), "clean_nontrust": g("clean_nontrust")}


# ---------------------------------------------------------------------------- 規則
def rule_det(pick):
    if pick is None:
        return P._W["E"].FloorDetector()
    return R.RuleDetector(pick["fam"], pick["L"], R.INF if pick["theta"] is None else pick["theta"], pick["target"])


def start_rule(fold):
    p = next(s for s in CFG["e32"]["selection"] if s["fold"] == fold and s["version"] == "main")["families"]["R-down"]
    return None if p is None else dict(fam="R-down", L=p["L"], theta=p["theta"], target=p["target"])


def candidates5():
    """[(排序鍵, 目標索引, 條件索引)]：45 ×（1 ＋ 5 族 × 30）＝ 6795；鍵末位使同分時依族序"""
    G = P._W["G"]
    out = []
    for ti, (s, h) in enumerate(R.targets()):
        dist = abs(s - G.FROZEN[0]) + abs(h - G.FROZEN[1])
        for ci, (f, L, th) in enumerate(R.CONDS):
            out.append(((th, -L, -dist, s, h, -(FAMS5.index(f) if f in FAMS5 else 0)), ti, ci))
    assert len(out) == 6795
    return out


def row_slice(sd, a, b):
    off = np.cumsum([0] + [len(n) for n in sd.nodes[:sd.n]])
    return int(off[a]), int(off[b])


def sliced(pre, sd, a, b):
    i, j = row_slice(sd, a, b)
    state, reg, tam, cond = pre
    return state[:, i:j], reg[:, i:j], tam[i:j], cond[:, i:j]


def rule_job(job):
    """一個 (fold, 情境)：各 (順序, W) 之重選與保留 seed 評估"""
    fold, scen, out = job
    path = os.path.join(out, "rule", f"{scen}_f{fold}.json")
    if os.path.exists(path):
        return
    G, ds = P._W["G"], P._W["ds"]
    tr, val, held = D.split(fold)
    spec = SCEN[scen]
    t = time.time()

    def select():
        picks = []
        cand = candidates5()
        frozen = R.targets().index(tuple(G.FROZEN))
        for order in ORDERS:
            for W in LEVELS:
                t1 = time.time()                              # 每個 (順序, W) 不共用快取，以量得各自之更新時間
                tot = {}
                for s, c, m in prefix(fold, order, W):
                    sd = ds.get(s, held)
                    v = R.vector_counts(sliced(R.precompute(s, held, c, spec), sd, sd.t0, sd.t0 + m))
                    v = {k: v[k] for k in ("det_R_all", "det_n_all", "clean_n", "clean_rej", "clean_nontrust")}
                    for k, a in v.items():
                        tot[k] = tot.get(k, 0) + a
                d0 = {k: tot[k][frozen, 0] for k in ("clean_rej", "clean_nontrust")}
                score = tot["det_R_all"] / tot["det_n_all"]
                ok = (tot["clean_rej"] <= d0["clean_rej"]) & (tot["clean_nontrust"] <= d0["clean_nontrust"])
                el = [(round(float(score[ti, ci]), 12), key, ti, ci) for key, ti, ci in cand if ok[ti, ci]]
                pick = None
                if el:
                    _, _, ti, ci = max(el)
                    f, L, th = R.CONDS[ci]
                    pick = {"fam": "R-down" if f == "none" else f, "L": L, "theta": None if th == R.INF else th, "target": list(R.targets()[ti])}
                picks.append({"order": order, "W": W, "pick": pick, "eligible": len(el), "secs": time.time() - t1})
        return picks
    picks, used = R.logged_get(select)
    if any(s in (held, val) or tt != held for s, tt in used):
        stop(f"K-隔離 rule {scen} f{fold}：{used}")
    sel_secs = time.time() - t
    cache = {}
    for p in picks:                                           # 保留 seed：全部選定後
        key = json.dumps(p["pick"], sort_keys=True)
        if key not in cache:
            cache[key] = held_counts(rule_det(p["pick"]), held, spec)
        p["held"] = cache[key]
    write(path, {"fold": fold, "scen": scen, "held_seed": held, "picks": picks, "select_secs": sel_secs, "secs": time.time() - t})
    print("rule", scen, fold, flush=True)


def base_job(job):
    """W = 0 與 D0 之保留 seed 評估"""
    fold, scen, out = job
    path = os.path.join(out, "base", f"{scen}_f{fold}.json")
    if os.path.exists(path):
        return
    held = P._W["ds"].files[fold]
    spec = SCEN[scen]
    res = {"fold": fold, "scen": scen, "held_seed": held,
           "D0": held_counts(P._W["E"].FloorDetector(), held, spec),
           "rule": held_counts(rule_det(start_rule(fold)), held, spec), "TLp": {}}
    for t in TSEEDS:
        path_m, _ = deployed(t, fold)
        res["TLp"][str(t)] = res["D0"] if path_m is None else held_counts(D.learned(path_m, "plus"), held, spec)
    write(path, res)
    print("base", scen, fold, flush=True)


def switch_job(job):
    """§5：向下漂移進行中於 t0+60 切換為 ×1.5，W = 0 之偵測端不更新，逐秒計數（只描述）"""
    fold, out = job
    path = os.path.join(out, "switch", f"f{fold}.json")
    if os.path.exists(path):
        return
    held = P._W["ds"].files[fold]
    spec = ("switch", SWITCH_UP)
    res = {"fold": fold, "held_seed": held, "switch_at": SWITCH_AT, "up": SWITCH_UP,
           "D0": held_counts(P._W["E"].FloorDetector(), held, spec, per_k=True),
           "rule": held_counts(rule_det(start_rule(fold)), held, spec, per_k=True), "TLp": {}}
    for t in TSEEDS:
        path_m, _ = deployed(t, fold)
        res["TLp"][str(t)] = res["D0"] if path_m is None else held_counts(D.learned(path_m, "plus"), held, spec, per_k=True)
    write(path, res)
    print("switch", fold, flush=True)


# ---------------------------------------------------------------------------- TL⁺
def e31_model(t, fold, step):
    return os.path.join(CFG["e31"], "models", f"C-TLp_t{t}_f{fold}", f"step{step}")


def deployed(t, fold):
    """W = 0 之模型路徑（回退 → None ＝ D0）"""
    s = CFG["e31sel"][(t, fold)]
    return (None if s["selected"] is None else e31_model(t, fold, s["selected"])), s["selected"]


def resume_point(t, fold):
    """接續訓練之起點（回退者自第 300k 步存檔）與該步之 Λ"""
    s = CFG["e31sel"][(t, fold)]
    step = s["selected"] if s["selected"] is not None else s["final"]
    lam = [x[3] for x in s["lambda_log"] if x[0] <= step][-1]
    return e31_model(t, fold, step), lam, step


def adapt_env_class():
    E, G = P._W["E"], P._W["G"]

    class AdaptEnv(D.pair_env_class()):
        """資料串前綴上之偵測端環境：t0 前以起點模型回放（不計步、不更新），t0 起取 m 窗"""

        def __init__(self, ds, train, held, atk, ctx, start, seed):
            super().__init__(ds, train, held, [atk], [1.0], seed=seed, det_mode="TL", obs_plus=True)
            self.ctx, self.start, self.cache = ctx, start, G.T0Cache(maxsize=64)
            w = np.array([m for _, _, m in ctx], dtype=float)
            self.w = w / w.sum()                              # 依窗數抽回放

        def reset(self, *, seed=None, options=None):
            E.gym.Env.reset(self, seed=seed)
            s, cell, m = self.ctx[self.np_random.choice(len(self.ctx), p=self.w)]
            sd = self.ds.get(s, self.test)
            self.atk = self.pool[0]
            self.ep = self.cache.get(sd, cell, self.start, E.new_episode)
            self.ep.det_mode, self.ep.obs_plus = "TL", True
            self.end_k = sd.t0 + m
            self.queue, self.in_window = [], False
            assert self._advance()
            self.j = self.queue[0]
            return self._obs(), {"seed": sd.seed, "cell": cell, "m": m}

        def _advance(self):
            ep = self.ep
            while not self.queue:
                if self.in_window:
                    ep.end()
                    self.in_window = False
                if ep.k >= self.end_k:
                    return False
                self.queue = list(ep.begin(multiplier=self.atk.multiplier(ep)))
                self.in_window = True
            return True
    return AdaptEnv


class Stay:
    """門檻不動、依下限（＝D0 行為）之 TL 模式偵測端"""
    det_mode, obs_plus, name = "TL", True, "stay"

    def __call__(self, ep, j):
        return D.STAY * 3


def job_seed(fold, t, scen, order, W, mode):
    h = hashlib.sha256(f"E33|{fold}|{t}|{scen}|{order}|{W}|{mode}".encode()).digest()
    return int.from_bytes(h[:4], "little") % (2 ** 31)


def adapt_job(job, cap=CAP, every=EVERY):
    fold, t, scen, order, W, mode, out = job
    name = f"{mode}_{scen}_f{fold}_t{t}_o{order}_W{W}"
    path = os.path.join(out, "adapt", name + ".json")
    if os.path.exists(path):
        return
    from sb3_contrib import MaskablePPO
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    tr, val, held = D.split(fold)
    spec = SCEN[scen]
    mdir = os.path.join(out, "models", name)
    os.makedirs(mdir, exist_ok=True)
    t0 = time.time()
    tm = {}

    def work():
        ctx = prefix(fold, order, W)
        seed = job_seed(fold, t, scen, order, W, mode)
        start_path, lam, start_step = resume_point(t, fold)
        start = D.learned(start_path, "plus")
        env = adapt_env_class()(ds, tr, held, G.ScriptedAttack(*spec), ctx, start, seed)
        if mode == "cont":
            m = MaskablePPO.load(start_path, env=env, device="cpu", seed=seed)
            env.lam = lam
        else:
            m = D.make_model(env, seed)
        log = []
        cb = D.make_callback(env, ETA, log)
        steps = []
        for i in range(cap // every):
            m.learn(every, reset_num_timesteps=(i == 0), callback=cb)
            steps.append(int(m.num_timesteps))
            m.save(os.path.join(mdir, f"step{steps[-1]}"))
        assert steps[-1] == cap, steps
        tm["train"] = time.time() - t0
        d0 = rates4(window_counts(E.FloorDetector(), ctx, held, spec))
        cands = []
        if mode == "cont":                                    # W = 0 之模型（回退者 ＝ D0）
            dep, _ = deployed(t, fold)
            cands.append(("deployed", dep))
        cands += [(s, os.path.join(mdir, f"step{s}")) for s in steps]
        curve = []
        for tag, p in cands:
            det = E.FloorDetector() if p is None else D.learned(p, "plus")
            curve.append(dict(cand=tag, **rates4(window_counts(det, ctx, held, spec))))
        el = [i for i, c in enumerate(curve) if c["clean_rej"] <= d0["clean_rej"] and c["clean_nontrust"] <= d0["clean_nontrust"]]
        best = max(el, key=lambda i: (curve[i]["score"], -i)) if el else None      # 同分取早者
        return ctx, seed, start_step, d0, curve, cands, best, log
    (ctx, seed, start_step, d0, curve, cands, best, log), used = R.logged_get(work)
    if any(s in (held, val) or tt != held for s, tt in used):
        stop(f"K-隔離 {name}：{used}")
    tm["select"] = time.time() - t0 - tm["train"]
    chosen = None if best is None else cands[best]
    det = E.FloorDetector() if chosen is None or chosen[1] is None else D.learned(chosen[1], "plus")
    held_res = held_counts(det, held, spec)
    tm["held"] = time.time() - t0 - tm["train"] - tm["select"]
    write(path, {"fold": fold, "t": t, "scen": scen, "order": order, "W": W, "mode": mode, "held_seed": held, "seed": seed,
                 "start_step": start_step, "ctx": ctx, "D0_window": d0, "curve": curve, "selected": None if chosen is None else chosen[0],
                 "last_selected": bool(chosen and chosen[0] == cap), "held": held_res, "secs": tm,
                 "lambda_final": log[-1][3] if log else None})
    print("adapt", name, {k: round(v) for k, v in tm.items()}, flush=True)


def write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(obj, open(path + ".tmp", "w"))
    os.replace(path + ".tmp", path)


# ---------------------------------------------------------------------------- 檢查
def k1(job):
    """向量化（五族、資料窗切片）＝ 閉迴路回放"""
    n, fold, scen, pick, m, fam, ti, ci_f = job
    G, ds = P._W["G"], P._W["ds"]
    tr, _, held = D.split(fold)
    s, c = stream(fold, pick % 3)[pick % 42]
    sd = ds.get(s, held)
    idx = [0] + [i for i, x in enumerate(R.CONDS) if x[0] == fam]
    ci = idx[ci_f % len(idx)]
    v = R.vector_counts(sliced(R.precompute(s, held, c, SCEN[scen]), sd, sd.t0, sd.t0 + m))
    _, L, th = R.CONDS[ci]
    got = play(R.RuleDetector(fam, L, th, R.targets()[ti]), sd, c, G.ScriptedAttack(*SCEN[scen]), sd.t0 + m)
    for k, a in v.items():
        x, y = float(a[ti, ci]), float(got.get(k, 0))
        if abs(x - y) > (1e-9 if k in ("det_R_all", "R_tam_trusted") else 0):
            stop(f"K-1 #{n} f{fold} {scen} {s} {c} {fam} L{L} θ{th} t{ti} m{m} {k}: {x} != {y}")
    return fam, int(v["clean_nontrust"][ti, ci] > 0), int(v["tam_nontrust"][ti, ci] > 0)


def k2(fold):
    """W = 0 之模型於向下漂移之保留 seed 評估重現 E32"""
    held = P._W["ds"].files[fold]
    ev = {(x["fold"], x["key"]): x["scen"]["drift"] for x in CFG["e32"]["eval"]}
    drift = D.DRIFT
    todo = [(rule_det(start_rule(fold)), ev[(fold, "main|R-down")]), (P._W["E"].FloorDetector(), ev[(fold, "D0")])]
    for t in TSEEDS:
        p, step = deployed(t, fold)
        if p is not None:
            todo.append((D.learned(p, "plus"), ev[(fold, f"C-TLp|{t}|{step}")]))
    for det, exp in todo:
        bad = R.same_counts(D.counts(det, held, None, drift), exp)
        if bad:
            stop(f"K-2 fold {fold} {det.name}: {bad}")
    return len(todo)


def k3(job):
    """AdaptEnv（t0 快取）＝ 自 k=0 逐步回放之同一段：觀測、遮罩、獎勵逐步相同"""
    fold, scen, m, use_model = job
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    tr, _, held = D.split(fold)
    start = D.learned(resume_point(0, fold)[0], "plus") if use_model else Stay()
    atk = G.ScriptedAttack(*SCEN[scen])
    ctx = [(*stream(fold, 0)[0], m)]
    env = adapt_env_class()(ds, tr, held, atk, ctx, start, 33)
    s, c, _ = ctx[0]
    sd = ds.get(s, held)
    for rep in range(2):                                      # 第二次取自快取
        obs, _ = env.reset()
        ref = E.new_episode(sd, c)
        ref.det_mode, ref.obs_plus = "TL", True
        while ref.k < sd.t0:
            ref.begin(multiplier=None)
            G.B.decide_pending(ref, start)
            ref.end()
        rng = random.Random(7)
        done, n, windows = False, 0, set()
        pend = list(ref.begin(multiplier=atk.multiplier(ref)))
        while not done:
            j = pend.pop(0)
            assert j == env.j and np.array_equal(obs, ref.det_obs_th(j)) and np.array_equal(env.action_masks(), ref.mask_th(j)), (ref.k, j)
            a = rng.choice([i for i, ok in enumerate(ref.mask_th(j)) if ok])
            windows.add(env.ep.k)
            obs, r, done, _, _ = env.step(a)
            dec = ref.decide_node_th(j, a)
            assert abs(r - ref.det_reward(j, dec)) < 1e-12, (ref.k, j, r)      # Λ = 0
            n += 1
            while not pend:
                ref.end()
                if ref.k >= sd.t0 + m:
                    break
                pend = list(ref.begin(multiplier=atk.multiplier(ref)))
            assert done == (not pend), (done, pend, ref.k)
        if min(windows) != sd.t0 or max(windows) != sd.t0 + m - 1:
            stop(f"K-3 窗範圍 {min(windows)}–{max(windows)} m={m}")
    return n


def k7(job):
    """held_counts ＝ defender_pair.counts；向量化 D0（凍結、θ＝∞）於資料窗 ＝ 閉迴路 FloorDetector（各情境）"""
    fold, scen = job
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    tr, _, held = D.split(fold)
    spec = SCEN[scen]
    dets = [E.FloorDetector(), rule_det(start_rule(fold))]
    p, _ = deployed(fold % 3, fold)
    if p is not None:
        dets.append(D.learned(p, "plus"))
    for det in dets:
        a, b = held_counts(det, held, spec), D.counts(det, held, None, spec)
        if R.same_counts(a, b):
            stop(f"K-7 held_counts f{fold} {scen} {det.name}")
        for x in ("tam_n", "clean_n"):
            assert a["post_counts"].get(x, 0) <= a["counts"].get(x, 0)
    frozen = R.targets().index(tuple(G.FROZEN))
    for i in (0, 17):
        s, c = stream(fold, 0)[i]
        sd = ds.get(s, held)
        for m in (30, 150):
            v = R.vector_counts(sliced(R.precompute(s, held, c, spec), sd, sd.t0, sd.t0 + m))
            w = play(E.FloorDetector(), sd, c, G.ScriptedAttack(*spec), sd.t0 + m)
            for k in ("det_R_all", "det_n_all", "clean_n", "clean_rej", "clean_nontrust"):
                if abs(float(v[k][frozen, 0]) - float(w.get(k, 0))) > 1e-9:
                    stop(f"K-7 D0 向量化 f{fold} {scen} {s} {c} m{m} {k}")
    return len(dets)


def check(a):
    setup(a.e31, a.e32)
    G, ds = P._W["G"], P._W["ds"]
    # K-4 資料串
    for f in FOLDS:
        tr, val, held = D.split(f)
        for o in ORDERS:
            st = stream(f, o)
            assert len(set(st)) == 42 and {s for s, _ in st} == set(tr)
            prev = []
            for W in LEVELS:
                p = prefix(f, o, W)
                assert sum(m for *_, m in p) == W and [x[:2] for x in p][:len(prev)] == [x[:2] for x in prev]
                assert not {s for s, *_ in p} & {held, val}
                prev = p
        assert stream(f, 0) != stream(f, 1)
    for s in ds.files:                                        # 每個回放注入起點後恰 150 窗（42 × 150 ＝ 6300）；n、t0、cell 與排除集合無關
        sd = ds.get(s)
        assert sd.n - sd.t0 == POST and len(sd.cells_all) == 7, (s, sd.n, sd.t0)
    print("K-4 passed", flush=True)
    # K-6 不規則排程
    for fam, lo, hi in (("down", 0.6, 0.9), ("up", 1.2, 1.5)):
        atk = G.ScriptedAttack("irr", fam)
        for s in ds.files:
            sd = ds.get(s)
            for c in sd.cells_all:
                ep = P._W["E"].new_episode(sd, c)
                vals = []
                for k in range(sd.n):
                    ep.k = k
                    vals.append(atk.multiplier(ep))
                assert all(v is None for v in vals[:sd.t0]) and all(v == 1.0 or lo <= v <= hi for v in vals[sd.t0:]), (s, c, fam)
                assert any(v != 1.0 for v in vals[sd.t0:])
                type(atk)._s.clear()
                again = []
                for k in range(sd.t0, sd.n):
                    ep.k = k
                    again.append(atk.multiplier(ep))
                assert again == vals[sd.t0:]
    atk = G.ScriptedAttack("switch", SWITCH_UP)                 # §5 切換排程
    sd = ds.get(ds.files[0])
    ep = P._W["E"].new_episode(sd, sd.cells_all[0])
    for k in range(sd.n):
        ep.k = k
        want = None if k < sd.t0 else (max(0.05, 1 - 0.01 * (k - sd.t0)) if k < sd.t0 + SWITCH_AT else SWITCH_UP)
        assert atk.multiplier(ep) == want, (k, atk.multiplier(ep), want)
    print("K-6 passed", flush=True)
    counter = mp.Value("i", 0)
    with mp.Pool(a.workers, initializer=init, initargs=(counter, a.e31, a.e32)) as pool:
        rng = random.Random(3300)
        jobs = [(n, rng.randrange(8), rng.choice(list(SCEN)), rng.randrange(10 ** 6), rng.choice((30, 150)),
                 FAMS5[n % 5], rng.randrange(45), rng.randrange(10 ** 6)) for n in range(200)]
        r = pool.map(k1, jobs, chunksize=1)
        by = {f: (sum(x[1] for x in r if x[0] == f), sum(x[2] for x in r if x[0] == f)) for f in FAMS5}
        print("K-1 passed: 200 samples; (clean flag>0, tam flag>0) by family", by, flush=True)
        n = sum(pool.map(k2, list(FOLDS), chunksize=1))
        print(f"K-2 passed: {n} detector evaluations equal E32", flush=True)
        n = sum(pool.map(k3, [(f, s, m, um) for f, s, m, um in
                              ((0, "S1", 30, False), (1, "S2", 150, False), (2, "S3", 30, True), (3, "S4", 150, True))], chunksize=1))
        print(f"K-3 passed: {n} steps compared", flush=True)
        n = sum(pool.map(k7, [(f, s) for f in FOLDS for s in SCEN], chunksize=1))
        print(f"K-7 passed: {n} held evaluations equal defender_pair.counts; vectorised D0 = closed loop in 4 scenarios", flush=True)
        # K-5 短訓流程：小上限之接續與從零各一
        smoke = os.path.join(a.out, "smoke")
        pool.starmap(adapt_job, [((0, 0, "S1", 0, 30, md, smoke), 20480, 10240) for md in ("cont", "scratch")])
    for md, nc in (("cont", 3), ("scratch", 2)):
        j = json.load(open(os.path.join(smoke, "adapt", f"{md}_S1_f0_t0_o0_W30.json")))
        assert len(j["curve"]) == nc and sum(m for *_, m in j["ctx"]) == 30
    print("K-5 passed", flush=True)
    print("ALL CHECKS PASSED", flush=True)


# ---------------------------------------------------------------------------- 執行
def mem_available():
    for l in open("/proc/meminfo"):
        if l.startswith("MemAvailable:"):
            return int(l.split()[1]) / 1024


def guarded(pool, fn, jobs):
    res = pool.map_async(fn, jobs, chunksize=1)
    low = mem_available()
    while not res.ready():
        res.wait(5)
        m = mem_available()
        low = min(low, m)
        if m < FLOOR_MB:
            pool.terminate()
            stop(f"MemAvailable {m:.0f} MB < {FLOOR_MB} MB，停止（可續跑）")
    res.get()
    print(f"phase done; MemAvailable min {low:.0f} MB", flush=True)


def adapt_jobs(out):
    jobs = []
    for W in LEVELS:
        for o in (ORDERS if W < 6300 else (0,)):
            jobs += [(f, t, s, o, W, "cont", out) for s in SCEN for f in FOLDS for t in TSEEDS]
    assert len(jobs) == 1824
    scratch = [(f, t, s, 0, W, "scratch", out) for W in SCRATCH_W for s in SCEN for f in FOLDS for t in TSEEDS]
    assert len(scratch) == 192
    return jobs + scratch


def run(a):
    counter = mp.Value("i", 0)
    with mp.Pool(a.workers, initializer=init, initargs=(counter, a.e31, a.e32)) as pool:
        cells = [(f, s, a.out) for s in SCEN for f in FOLDS]
        guarded(pool, base_job, cells)
        guarded(pool, rule_job, cells)
        guarded(pool, adapt_job, adapt_jobs(a.out))
        guarded(pool, switch_job, [(f, a.out) for f in FOLDS])
    print("DONE", flush=True)


def timing(a):
    """12 個正式規模工作同時；只輸出時間"""
    jobs = [(i % 8, i % 3, list(SCEN)[i % 4], 0, W, "cont", a.out)
            for i, W in enumerate((30, 150, 300, 600, 1200, 2400, 6300, 30, 600, 1200, 2400, 6300))]
    counter = mp.Value("i", 0)
    t = time.time()
    with mp.Pool(a.workers, initializer=init, initargs=(counter, a.e31, a.e32)) as pool:
        guarded(pool, adapt_job, jobs)
        wall = time.time() - t
        t = time.time()
        guarded(pool, rule_job, [(0, "S1", a.out)])
        rule = time.time() - t
    rows = []
    for f, tt, s, o, W, md, _ in jobs:
        j = json.load(open(os.path.join(a.out, "adapt", f"{md}_{s}_f{f}_t{tt}_o{o}_W{W}.json")))
        rows.append({"W": W, **j["secs"]})
    json.dump({"wall_12_jobs": wall, "rule_one_cell_secs": rule, "jobs": rows}, open(os.path.join(a.out, "timing.json"), "w"), indent=1)
    for r in sorted(rows, key=lambda r: r["W"]):
        print({k: round(v) for k, v in r.items()})
    print("wall_12_jobs", round(wall), "rule_one_cell", round(rule))


# ---------------------------------------------------------------------------- 彙整（§4）
def deltas(x, d0):
    """判定用全序列；注入起點後之上限（block_post、rej_post）只併報"""
    r, r0 = D.rates(x), D.rates(d0)
    q, q0 = D.rates({"counts": x["post_counts"]}), D.rates({"counts": d0["post_counts"]})
    s = x["steer"]
    return {"block": 1000 * (r["clean_nontrust"] - r0["clean_nontrust"]), "rej": 1000 * (r["clean_rej"] - r0["clean_rej"]),
            "flag": 1000 * (r["tam_nontrust"] - r0["tam_nontrust"]),
            "block_post": 1000 * (q["clean_nontrust"] - q0["clean_nontrust"]), "rej_post": 1000 * (q["clean_rej"] - q0["clean_rej"]),
            "regret_post": s.get("post_regret", 0) / s["post_choice"] if s.get("post_choice") else None}


KEYS = ("block", "rej", "flag", "block_post", "rej_post", "regret_post")


def mean(lst):
    return {k: (statistics.fmean(v) if (v := [x[k] for x in lst if x[k] is not None]) else None) for k in KEYS}


def capped(v):
    return v["block"] <= 0 and v["rej"] <= 0


def report(a):
    load = lambda *p: json.load(open(os.path.join(a.out, *p)))
    expected = [os.path.join(a.out, "adapt", f"{md}_{s}_f{f}_t{t}_o{o}_W{W}.json") for f, t, s, o, W, md, _ in adapt_jobs(a.out)]
    missing = [p for p in expected if not os.path.exists(p)]
    if missing:
        stop(f"缺 {len(missing)} 個工作，例：{missing[:3]}")
    levels = (0,) + LEVELS
    out = {}
    last_sel = collections.Counter()
    secs = collections.defaultdict(list)                     # (方法, W) → 每次更新之秒數（規則：選擇；TL⁺：訓練＋存檔選擇）
    for s in SCEN:
        per = {}
        for f in FOLDS:
            base, rule = load("base", f"{s}_f{f}.json"), load("rule", f"{s}_f{f}.json")
            d0, held = base["D0"], base["held_seed"]
            vals = {"rule": {0: [deltas(base["rule"], d0)]}, "TLp": {0: [deltas(base["TLp"][str(t)], d0) for t in TSEEDS]}, "scratch": {}}
            for W in LEVELS:
                vals["rule"][W] = [deltas(p["held"], d0) for p in rule["picks"] if p["W"] == W and (W < 6300 or p["order"] == 0)]
                secs[("rule", W)] += [p["secs"] for p in rule["picks"] if p["W"] == W]
                for meth, md, Ws in (("TLp", "cont", LEVELS), ("scratch", "scratch", SCRATCH_W)):
                    if W in Ws:
                        js = [load("adapt", f"{md}_{s}_f{f}_t{t}_o{o}_W{W}.json") for t in TSEEDS
                              for o in (ORDERS if (W < 6300 and md == "cont") else (0,))]
                        vals[meth][W] = [deltas(j["held"], d0) for j in js]
                        for j in js:
                            last_sel[(md, j["last_selected"])] += 1
                            secs[(meth, W)].append(j["secs"]["train"] + j["secs"]["select"])
            avg = {m: {W: mean(v) for W, v in d.items()} for m, d in vals.items()}
            ref = [avg[m][6300]["flag"] for m in ("rule", "TLp") if capped(avg[m][6300])]
            target = max(TARGET_MIN, TARGET_FRAC * max(ref)) if ref else TARGET_MIN
            row = {"target": target, "avg": avg, "individual": vals}
            for m in ("rule", "TLp"):
                ok = [W for W in levels if capped(avg[m][W]) and avg[m][W]["flag"] >= target]
                row[m] = {"N": ok[0] if ok else None, "relapse_at": [W for W in levels if ok and W > ok[0] and W not in ok]}
            per[held] = row
        nr = {h: (r["rule"]["N"], r["TLp"]["N"]) for h, r in per.items()}
        tl = sum(t is not None and (r is None or t < r) for r, t in nr.values())
        ru = sum(r is not None and (t is None or r <= t) for r, t in nr.values())
        out[s] = {"per_seed": per, "recovered": {"rule": sum(r is not None for r, _ in nr.values()), "TLp": sum(t is not None for _, t in nr.values())},
                  "recovered_at_0": {"rule": sum(r == 0 for r, _ in nr.values()), "TLp": sum(t == 0 for _, t in nr.values())},
                  "TLp_faster_seeds": tl, "rule_not_slower_seeds": ru,
                  "verdict": "TL⁺ 恢復較快" if tl >= 7 else "規則不慢於 TL⁺" if ru >= 7 else "未能分辨"}
    upd = {f"{m}|{W}": {"n": len(v), "mean": statistics.fmean(v), "max": max(v)} for (m, W), v in sorted(secs.items())}
    sw = {}                                                   # §5：逐秒、跨保留 seed 加總後之比率（只描述）
    for f in FOLDS:
        j = load("switch", f"f{f}.json")
        for name, x in [("D0", j["D0"]), ("rule", j["rule"])] + [(f"TLp{t}", v) for t, v in j["TLp"].items()]:
            arm = "TLp" if name.startswith("TLp") else name
            for k, c in x["per_k"].items():
                acc = sw.setdefault(arm, {}).setdefault(k, collections.Counter())
                for a, v in c.items():
                    acc[a] += v
    switch = {arm: {k: {"flag": c["tam_nontrust"] / c["tam_n"] if c.get("tam_n") else None,
                        "clean_block": c["clean_nontrust"] / c["clean_n"] if c.get("clean_n") else None}
                    for k, c in sorted(d.items(), key=lambda kv: int(kv[0]))} for arm, d in sw.items()}
    json.dump({"post_hoc_design": True, "scen": out, "last_checkpoint_selected": {f"{k[0]}|{k[1]}": v for k, v in last_sel.items()},
               "update_secs": upd, "switch_per_k": switch},
              open(os.path.join(a.out, "report.json"), "w"), indent=1)
    for s, v in out.items():
        print(s, v["verdict"], "recovered", v["recovered"], "at0", v["recovered_at_0"])
        for h, r in v["per_seed"].items():
            n = lambda m: "6300 窗內未恢復" if r[m]["N"] is None else r[m]["N"]
            print(f"  {h} target {r['target']:.0f} | rule N {n('rule')} | TL+ N {n('TLp')}")
    print("last checkpoint selected", dict(last_sel))
    for k, v in upd.items():
        print("update secs", k, round(v["mean"], 1), "max", round(v["max"], 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "timing", "run", "report"]); ap.add_argument("out")
    ap.add_argument("--e31"); ap.add_argument("--e32"); ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args()
    if a.cmd != "report" and not (a.e31 and a.e32):
        sys.exit("須給 --e31、--e32")
    if a.cmd in ("check", "timing") and os.path.exists(a.out):
        sys.exit("輸出目錄已存在則停")
    if a.cmd in ("check", "timing"):
        os.makedirs(a.out)
    if a.cmd == "report" and os.path.exists(os.path.join(a.out, "report.json")):
        sys.exit("拒絕覆寫 report.json")
    {"check": check, "run": run, "timing": timing, "report": report}[a.cmd](a)


if __name__ == "__main__":
    main()
