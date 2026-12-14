#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""e33_stage2.py — E33 第二階段：TL⁺ 與簡單規則之防禦比較（PSRO；docs/thesis/E33_stage2_psro_spec.md §12）。
匯入 psro／defender_pair／rule_baseline／e33_stage1，不改既有檔。
usage（環境同 E31）:
  e33_stage2.py check  OUT --e31 DIR --e32 DIR            檢查 P-1–P-5、P-7、P-8（任一失敗即停）
  e33_stage2.py timing OUT --e31 DIR --e32 DIR            P-6 短跑；只輸出時間與記憶體
  e33_stage2.py run    OUT --e31 DIR --e32 DIR --config F  各輪 PSRO（可續跑；不開啟保留 seed）
  e33_stage2.py final  OUT --e31 DIR --e32 DIR            凍結清單 → 利用者 → 保留 seed 評估
  e33_stage2.py report OUT                                依 §5 彙整
§6（新 seed）不在本程式。"""
import argparse, collections, glob, hashlib, json, multiprocessing as mp, os, statistics, sys, time

import numpy as np
import psro as P
import defender_pair as D
import rule_baseline as R
import e33_stage1 as S1
import e33s2_logic as L

FOLDS, TSEEDS, ARMS = list(range(8)), [0, 1, 2], ("L", "R")
ETA, LEVEL = 0.05, "O-full"
A0 = {"drift": [("drift", 0.01)], "e30": [("step", 0.6), ("step", 0.8), ("drift", 0.01)]}
UNKNOWN = [("step", 0.6), ("step", 0.8), ("drift", 0.01), ("drift", -0.01), ("irr", "down"), ("irr", "up")]
CHOICES = ("a0", "l_cap", "l_every", "include_previous", "r_shortlist", "cap_basis", "br_max", "br_every")
FIXED = {"K": 6, "att_seeds": 3, "eps_atk": 0.01, "margin": 0.01}    # §11 已確認／§2a／E30 §6
TRIAL = dict(FIXED, a0="drift", include_previous=True, r_shortlist=20, cap_basis="clean+exploiter",
             K=1, br_max=20480, br_every=10240, l_cap=20480, l_every=10240)
_MODELS = {}
FILES = []                                                   # 8 個 seed（files_list 填入）


def stop(msg):
    raise RuntimeError("✗ " + msg)


# ---------------------------------------------------------------------------- 接入與策略
def require_str(ds):
    """本程式取 seed 一律用文字；數字會使留一估計量之排除失效而不報錯（§15）。只包住本程序之實例，不改共用類別。"""
    if getattr(ds, "_e33s2_str", False):
        return
    orig = ds.get

    def get(seed, test=None):
        if type(seed) is not str or not (test is None or type(test) is str):
            stop(f"seed 須為文字：{seed!r}, {test!r}")
        return orig(seed, test)
    ds.get, ds._e33s2_str = get, True


def setup(e31=None, e32=None):
    S1.setup(e31, e32)
    G = P._W["G"]
    require_str(P._W["ds"])
    if getattr(G, "_e33s2", False):
        return
    base = G.ScriptedAttack

    class Attack(base):
        """kind = traj：重放已記錄之乘數序列（規則重選之向量化用）"""
        traj = {}

        def multiplier(self, ep):
            if self.kind != "traj":
                return super().multiplier(ep)
            return self.traj[self.param][(ep.sd.seed, ep.atk, ep.k)]
    G.ScriptedAttack, G._e33s2 = Attack, True


def init(counter, e31, e32):
    S1.init(counter, None, None)
    setup(e31, e32)


def model(path, cls):
    if (path, cls) not in _MODELS:
        if len(_MODELS) > 60:
            _MODELS.clear()
        if cls == "tl":
            from sb3_contrib import MaskablePPO
            _MODELS[path, cls] = MaskablePPO.load(path, device="cpu")
        else:
            from stable_baselines3 import PPO
            _MODELS[path, cls] = PPO.load(path, device="cpu")
    return _MODELS[path, cls]


def load_det(d):
    """描述 → 偵測端；name 一律取描述之唯一名稱（T0Cache 以 name 為鍵）"""
    E = P._W["E"]
    if d["kind"] == "floor":
        det = E.FloorDetector()
    elif d["kind"] == "rule":
        p = d["pick"]
        det = R.RuleDetector(p["fam"], p["L"], R.INF if p["theta"] is None else p["theta"], p["target"])
    else:
        det = E.LearnedDetector(model(d["path"], "tl"), d["name"], "TL", True)
    det.name = d["name"]
    return det


def load_atk(a):
    if a is None:
        return None
    if a["kind"] == "scripted":
        return P._W["G"].ScriptedAttack(a["attack"], a["param"])
    return P._W["E"].LearnedAttacker(model(a["path"], "ppo"), LEVEL, a["name"])


def scripted(kind, param):
    return {"name": f"S_{kind}_{param}", "kind": "scripted", "attack": kind, "param": param}


FLOOR = {"name": "D0", "kind": "floor"}


def ident(d):
    return json.dumps([d["kind"], d.get("path"), d.get("pick")], sort_keys=True)


def start_det(arm, fold, t):
    """第 0 輪：L = E31 C-TL⁺ 選定模型；R = E32 R-down 選定規則；回退者 = D0"""
    if arm == "L":
        path, _ = S1.deployed(t, fold)
        if path is None:
            return dict(FLOOR, src_round=0)
        return {"name": f"L_f{fold}t{t}_r0", "kind": "tl", "path": path, "lam": S1.resume_point(t, fold)[1], "src_round": 0}
    pick = S1.start_rule(fold)
    if pick is None:
        return dict(FLOOR, src_round=0)
    return {"name": f"R_f{fold}t{t}_r0", "kind": "rule", "pick": pick, "src_round": 0}


# ---------------------------------------------------------------------------- 純誘導（v0.5；E33_stage2_exploiter_addendum.md）
def pure_hit(ep):
    """剛結束之窗是否成功誘導（0/1）：有決策、選中攻擊者、且非最佳。無決策 = 0。訓練獎勵與指標共用本函式。"""
    ch, opt = ep.last_steer[:2]
    return int(ch is not None and ch == ep.atk and ch != opt)


def fixed_add(c, ep):
    """固定評估窗 = k ≥ t0 且真值候選 ≥ 2（與偵測端、攻擊者無關）。於 ep.end() 後呼叫。"""
    k = ep.k - 1
    if k >= ep.sd.t0 and len(ep.sd.truth[k]) >= 2:
        c["n"] += 1
        c["decided"] += ep.last_steer[0] is not None
        c["lure_all"] += pure_hit(ep)


def pure_env_class():
    E = P._W["E"]

    class PureLureEnv(E.AttackerEnv):
        """觀測、動作、轉移同 AttackerEnv；只把獎勵換成固定評估窗之成功誘導（不扣偵測）。"""

        def _run_window(self, a):
            super()._run_window(a)
            if a is not None:
                k = self.ep.k - 1
                self._act_hit = pure_hit(self.ep) if len(self.ep.sd.truth[k]) >= 2 else 0

        def step(self, action):
            obs, _, done, trunc, info = super().step(action)
            return obs, float(self._act_hit), done, trunc, info
    return PureLureEnv


def pure_score(atk, dets, tr, held):
    """訓練 seed 上對偵測端混合之 E_all（成功誘導 ÷ 固定評估窗），依混合機率加權"""
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    total = 0.0
    for p, d in dets:
        det, c = load_det(d), collections.Counter()
        for s in tr:
            sd = ds.get(s, held)
            for cell in sd.cells_all:
                ep = P._W["cache"].get(sd, cell, det, E.new_episode)
                assert ep.k <= sd.t0
                while ep.k < sd.n:
                    G.step_window(ep, det, atk.multiplier(ep))
                    fixed_add(c, ep)
        total += p * c["lure_all"] / c["n"]
    return total


def pure_block(arms_sup, X, load, n_x):
    """arms_sup = {臂: [(防禦名, 機率)]}；X = {(臂, 利用者種子): 攻擊者名}；load(防禦名, 攻擊者名) → 評估結果。
    E_all 取各種子混合值之最大者；併列決策可用率、條件式誘導率與兩項上限相對 D0 之超出。"""
    out = {}
    for arm, sup in arms_sup.items():
        rows = []
        for k in range(n_x):
            res = [(p, load(d, X[arm, k])) for d, p in sup]
            base = load("D0", X[arm, k])["counts"]
            row = {"E_all": sum(p * r["fixed"]["lure_all"] / r["fixed"]["n"] for p, r in res),
                   "availability": sum(p * r["fixed"]["decided"] / r["fixed"]["n"] for p, r in res),
                   "E_cond_own": sum(p * L.ratio(r["counts"], "lure", "lure_opp") for p, r in res)}
            for q in ("clean_rej", "clean_nontrust"):
                row["excess_" + q] = sum(p * L.ratio(r["counts"], q, "clean_n") for p, r in res) - L.ratio(base, q, "clean_n")
            rows.append(row)
        out[arm] = {"E_all": max(r["E_all"] for r in rows), "each": rows}
    return out


# ---------------------------------------------------------------------------- 評估
def counts(det, seed, held, atk, record=False, fixed=False):
    """同 defender_pair.counts，但攻擊者為物件；record 時另列誘導機會窗之結果 {"cell|k": 0/1}"""
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    sd = ds.get(seed, held)
    tot, nav, lure, fix = collections.Counter(), collections.Counter(), {}, collections.Counter(n=0, decided=0, lure_all=0)
    for cell in ([None] if atk is None else sd.cells_all):
        ep = E.new_episode(sd, cell) if cell is not None else G.Episode(sd, None)
        ep.det_mode, ep.obs_plus = getattr(det, "det_mode", "F"), getattr(det, "obs_plus", False)
        while ep.k < sd.n:
            k = ep.k
            ep.begin(multiplier=None if atk is None else atk.multiplier(ep))
            G.B.decide_pending(ep, det)
            a, b = ep.stats.get("lure_opp", 0), ep.stats.get("lure", 0)
            ep.end()
            fixed_add(fix, ep)
            if record and ep.stats.get("lure_opp", 0) > a:
                lure[f"{cell}|{k}"] = int(ep.stats.get("lure", 0) - b)
            ch, _, reg, _, decs = ep.last_steer
            h = "post" if k >= sd.t0 else "pre"
            nav[h + "_win"] += 1
            nav[h + "_noadm"] += not any(decs[j] == "trusted" for j in sd.nodes[k])
            if ch is not None and not np.isnan(reg):
                nav[h + "_choice"] += 1; nav[h + "_regret"] += reg
        for key, v in ep.stats.items():
            tot[key] += v
    res = {"counts": dict(tot), "steer": dict(nav)}
    if record:
        res["lure"] = lure
    if fixed:
        res["fixed"] = dict(fix)
    return res


def mix_metrics(det, opps, seeds, held):
    """opps = [(機率, 攻擊者描述)]：各對手於 seeds 之計數相加 → 依機率加權之比率（閉迴路）"""
    rows = []
    for p, a in opps:
        atk, tot = load_atk(a), collections.Counter()
        for s in seeds:
            for k, v in counts(det, s, held, atk)["counts"].items():
                tot[k] += v
        rows.append((p, tot))
    return L.weighted(rows)


def sel_metrics(det, opps, seeds, held):
    """選擇用：對手混合下之指標，另附無攻擊重放之兩項上限（"clean"；§12.2，與 cap_basis 一致）"""
    m = mix_metrics(det, opps, seeds, held)
    tot = collections.Counter()
    for s in seeds:
        for k, v in counts(det, s, held, None)["counts"].items():
            tot[k] += v
    m["clean"] = L.weighted([(1.0, tot)])
    return m


def atk_score(atk, dets, tr, held):
    """攻擊者於訓練 seed 對偵測端混合之期望每步 reward（同 psro._val_score 之攻擊者口徑）"""
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    rows = []
    for p, d in dets:
        det, tot = load_det(d), collections.Counter()
        for s in tr:
            sd = ds.get(s, held)
            for cell in sd.cells_all:
                ep = P._W["cache"].get(sd, cell, det, E.new_episode)
                G.run_episode(ep, det, atk)
                for k, v in ep.stats.items():
                    tot[k] += v
        rows.append((p, tot))
    return L.weighted(rows)["atk"]


def support(pool, sigma):
    keep = [(float(p), s) for p, s in zip(sigma, pool) if p > 1e-12]
    z = sum(p for p, _ in keep)
    return [(p / z, s) for p, s in keep]


def isolated(fn, allowed, test, name):
    """執行 fn 並斷言只開啟 allowed 之 seed，且估計量排除參數 = test（§7 P-3）"""
    res, used = R.logged_get(fn)
    bad = [(s, t) for s, t in used if s not in allowed or t != test]
    if bad or not used:
        stop(f"P-3 隔離 {name}：{bad or '未開啟任何 seed'}")
    return res, sorted({s for s, _ in used})


def done(path):
    return os.path.exists(path)


# ---------------------------------------------------------------------------- 工作
def atk_job(j):
    """攻擊者（最佳回應／利用者／探索檢查）：對偵測端混合自零訓練，訓練 seed 上保留最佳存檔"""
    if done(j["path"]):
        return
    from stable_baselines3 import PPO
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    tr, _, held = D.split(j["fold"])
    mdir = j["path"][:-5]
    os.makedirs(mdir, exist_ok=True)
    t0 = time.time()

    def work():
        P._W["cache"] = G.T0Cache(maxsize=1024)
        dets = [load_det(d) for _, d in j["dets"]]
        pure = j.get("reward") == "pure"
        env = (pure_env_class() if pure else E.AttackerEnv)(ds, tr, held, dets, [p for p, _ in j["dets"]], LEVEL, seed=j["seed"])
        env.t0_cache = P._W["cache"]
        m = PPO("MlpPolicy", env, seed=j["seed"], verbose=0, device="cpu", **{k: v for k, v in P.HP.items() if k != "policy"})
        m._zt_level = LEVEL
        curve, best = [], None
        while m.num_timesteps < j["max"]:
            m.learn(j["every"], reset_num_timesteps=False)
            sc = (pure_score if pure else atk_score)(E.LearnedAttacker(m, LEVEL, "val"), j["dets"], tr, held)
            curve.append([int(m.num_timesteps), sc])
            if best is None or sc > best[0]:                 # 同分取早者
                best = (sc, int(m.num_timesteps))
                m.save(os.path.join(mdir, "best"))
        return curve, best
    (curve, best), used = isolated(work, set(tr), held, j["path"])
    S1.write(j["path"], {"job": j, "curve": curve, "score": best[0], "best_step": best[1], "model": os.path.join(mdir, "best.zip"),
                         "opened": used, "secs": time.time() - t0})
    print("atk", os.path.relpath(j["path"]), round(time.time() - t0), flush=True)


def choose(cands, d0, history, opps, val, held, include_previous):
    """§2：合格候選取 score 最高；無 → 本輪重檢上一輪與更早之防禦；皆不合格 → D0"""
    i = L.pick_best(cands, d0)
    if i is not None:
        return cands[i][0], {"fallback": None}
    checked = {}

    def ok(d):
        checked[d["name"]] = m = sel_metrics(load_det(d), opps, [val], held)
        return L.eligible(m, d0)
    got, log = L.fallback(history, ok)
    log = [dict(x, metrics=checked[x["name"]]) for x in log]
    return (got if got is not None else dict(FLOOR, src_round=None)), {"fallback": log}


def l_job(j):
    """L：自上一輪採用之防禦接續訓練（限制項），驗證 seed 選存檔"""
    if done(j["path"]):
        return
    from sb3_contrib import MaskablePPO
    ds = P._W["ds"]
    tr, val, held = D.split(j["fold"])
    mdir = j["path"][:-5]
    os.makedirs(mdir, exist_ok=True)
    t0 = time.time()
    prev = j["history"][-1]

    def work():
        if prev["kind"] == "tl":
            start, lam = prev["path"], prev["lam"]
        else:                                                # 上一輪採用 D0：自第 0 輪接續點
            start, lam, _ = S1.resume_point(j["t"], j["fold"])
        env = D.pair_env_class()(ds, tr, held, [load_atk(a) for _, a in j["opps"]], [p for p, _ in j["opps"]],
                                 seed=j["seed"], det_mode="TL", obs_plus=True)
        m = MaskablePPO.load(start, env=env, device="cpu", seed=j["seed"])
        env.lam = lam
        log = []
        cb = D.make_callback(env, ETA, log)
        new, first = [], True
        while first or m.num_timesteps < j["max"]:
            m.learn(j["every"], reset_num_timesteps=first, callback=cb)
            first = False
            p = os.path.join(mdir, f"step{int(m.num_timesteps)}")
            m.save(p)
            new.append({"name": f"L_f{j['fold']}t{j['t']}_r{j['round']}", "kind": "tl", "path": p, "lam": env.lam, "src_round": j["round"]})
        secs_train = time.time() - t0
        d0 = sel_metrics(load_det(FLOOR), j["opps"], [val], held)
        cands = []
        if j["include_previous"] and prev["kind"] != "floor":
            cands.append((prev, sel_metrics(load_det(prev), j["opps"], [val], held)))
        for d in new:                                        # 各存檔同名，逐一載入評估
            cands.append((d, sel_metrics(P._W["E"].LearnedDetector(model(d["path"], "tl"), d["path"], "TL", True), j["opps"], [val], held)))
        pick, info = choose(cands, d0, j["history"], j["opps"], val, held, j["include_previous"])
        return start, d0, cands, pick, info, log, secs_train
    (start, d0, cands, pick, info, log, secs_train), used = isolated(work, set(tr) | {val}, held, j["path"])
    S1.write(j["path"], {"job": j, "start": start, "D0_val": d0, "curve": [{"cand": d, **m} for d, m in cands], "adopted": pick,
                         "updated": ident(pick) != ident(prev), **info, "lambda_log": log, "opened": used,
                         "secs_train": secs_train, "secs": time.time() - t0})
    print("def L", os.path.relpath(j["path"]), round(time.time() - t0), flush=True)


def open_loop_shortlist(opps, prev, seeds, held, M, exclude):
    """以目前採用之防禦記錄各對手於 seeds 之乘數序列 → 6,795 候選向量化 → 合格且分數最高之 M 個"""
    G, ds = P._W["G"], P._W["ds"]
    ref = load_det(prev)
    score = rej = ntr = 0
    for n, (p, a) in enumerate(opps):
        atk, rec = load_atk(a), {}

        class Rec:
            name = atk.name

            def multiplier(self, ep):
                rec[ep.sd.seed, ep.atk, ep.k] = x = atk.multiplier(ep)
                return x
        key = f"job{n}"
        G.ScriptedAttack.traj[key] = rec
        tot = {}
        for s in seeds:
            counts(ref, s, held, Rec())
            for cell in ds.get(s, held).cells_all:
                v = R.vector_counts(R.precompute(s, held, cell, ("traj", key)))
                for k in ("det_R_all", "det_n_all", "clean_n", "clean_rej", "clean_nontrust"):
                    tot[k] = tot.get(k, 0) + v[k]
        del G.ScriptedAttack.traj[key]
        score = score + p * tot["det_R_all"] / tot["det_n_all"]
        rej = rej + p * tot["clean_rej"] / np.maximum(tot["clean_n"], 1)
        ntr = ntr + p * tot["clean_nontrust"] / np.maximum(tot["clean_n"], 1)
    frozen = R.targets().index(tuple(G.FROZEN))
    ok = (rej <= rej[frozen, 0] + L.TOL) & (ntr <= ntr[frozen, 0] + L.TOL)
    el = sorted(((round(float(score[ti, ci]), 12), key, ti, ci) for key, ti, ci in S1.candidates5() if ok[ti, ci]), reverse=True)
    out = []
    for sc, _, ti, ci in el:
        f, Ln, th = R.CONDS[ci]
        pick = {"fam": "R-down" if f == "none" else f, "L": Ln, "theta": None if th == R.INF else th, "target": list(R.targets()[ti])}
        if ident({"kind": "rule", "pick": pick}) in exclude:
            continue
        out.append((pick, sc))
        if len(out) == M:
            break
    return out, len(el)


def r_job(j):
    """R：開迴路短名單 → 閉迴路（與 L 同口徑）驗證 seed 選取"""
    if done(j["path"]):
        return
    tr, val, held = D.split(j["fold"])
    t0 = time.time()
    prev = j["history"][-1]

    def work():
        exclude = set()
        if prev["kind"] == "rule":
            exclude.add(ident(prev))                         # 目前規則不進短名單；是否列為候選由 include_previous 決定
        short, n_el = open_loop_shortlist(j["opps"], prev, tr, held, j["shortlist"], exclude)
        secs_open = time.time() - t0
        d0 = sel_metrics(load_det(FLOOR), j["opps"], [val], held)
        cands = []
        if j["include_previous"] and prev["kind"] != "floor":
            cands.append((prev, sel_metrics(load_det(prev), j["opps"], [val], held)))
        for i, (pick, sc) in enumerate(short):
            d = {"name": f"R_f{j['fold']}t{j['t']}_r{j['round']}", "kind": "rule", "pick": pick, "src_round": j["round"], "open_score": sc}
            det = load_det(d)
            det.name = f"{d['name']}#{i}"
            cands.append((d, sel_metrics(det, j["opps"], [val], held)))
        pick, info = choose(cands, d0, j["history"], j["opps"], val, held, j["include_previous"])
        return d0, cands, pick, info, n_el, secs_open
    (d0, cands, pick, info, n_el, secs_open), used = isolated(work, set(tr) | {val}, held, j["path"])
    S1.write(j["path"], {"job": j, "D0_val": d0, "curve": [{"cand": d, **m} for d, m in cands], "adopted": pick,
                         "updated": ident(pick) != ident(prev), **info, "open_eligible": n_el, "opened": used,
                         "secs_open": secs_open, "secs": time.time() - t0})
    print("def R", os.path.relpath(j["path"]), round(time.time() - t0), flush=True)


def def_job(j):
    return (l_job if j["arm"] == "L" else r_job)(j)


def payoff_job(j):
    if done(j["path"]):
        return
    tr, _, held = D.split(j["fold"])
    t0 = time.time()

    def work():
        det, atk, tot = load_det(j["det"]), load_atk(j["atk"]), collections.Counter()
        for s in tr:
            for k, v in counts(det, s, held, atk)["counts"].items():
                tot[k] += v
        return tot
    tot, used = isolated(work, set(tr), held, j["path"])
    S1.write(j["path"], {"job": j, "u_det": L.ratio(tot, "det_R_all", "det_n_all"), "u_atk": L.ratio(tot, "atk_R", "atk_n"),
                         "counts": tot, "opened": used, "secs": time.time() - t0})


# ---------------------------------------------------------------------------- 各輪
SOLVE_TIMEOUT = 60                                           # 秒；工程上限，非方法參數


def _solve_child(conn, solver, A, B):
    try:
        conn.send(("ok", solver(A, B)))
    except BaseException as e:                               # noqa: BLE001  含 psro.solve 之 SystemExit
        conn.send(("error", repr(e)))


def solve_meta(A, B, dump, info, solver=None, timeout=SOLVE_TIMEOUT):
    """A[防禦, 攻擊] = 防禦端報酬、B[防禦, 攻擊] = 攻擊端報酬；各端只用自己的矩陣。
    任一方只有一個策略（v0.4）：另一方取自身矩陣之最大者，平手取策略順序中第一個（np.argmax）。
    其餘於子行程呼叫 psro.solve；逾時則終止子行程、寫出報酬表後停止（不依賴訊號中斷迴圈）。"""
    A, B = np.asarray(A, float), np.asarray(B, float)
    m, n = A.shape
    assert B.shape == (m, n) and m and n and np.isfinite(A).all() and np.isfinite(B).all(), (A, B)
    if m == 1 or n == 1:
        i = 0 if m == 1 else int(np.argmax(A[:, 0]))         # 防禦端：自己的 A
        j = 0 if n == 1 else int(np.argmax(B[0, :]))         # 攻擊端：自己的 B
        s, t = np.zeros(m), np.zeros(n)
        s[i] = t[j] = 1.0
        return s, t, "single_strategy_best_response(first)"
    ctx = mp.get_context("fork")
    here, there = ctx.Pipe(duplex=False)
    child = ctx.Process(target=_solve_child, args=(there, solver or P.solve, A, B), daemon=True)
    child.start()
    there.close()
    got = None
    if here.poll(timeout):
        try:
            got = here.recv()
        except EOFError:
            got = ("error", "子行程未回傳結果即結束")
    if got is None or got[0] == "error":
        child.kill()
    child.join()
    here.close()
    if got is None or got[0] == "error":
        why = f"逾時 {timeout} s" if got is None else got[1]
        os.makedirs(os.path.dirname(dump), exist_ok=True)
        with open(dump, "w") as f:
            json.dump(dict(info, u_det=A.tolist(), u_atk=B.tolist(), timeout_s=timeout, reason=why), f, indent=1)
        stop(f"meta-solver {why}；報酬表已存 {dump}")
    return got[1]


def p5_single(out):
    """P-5（v0.4）：單策略形狀之最佳回應核對與逾時路徑。(A, B, 期望防禦索引, 期望攻擊索引)"""
    cases = [([[-3]], [[-7]], 0, 0),
             ([[9, -1]], [[-5, -2]], 0, 1), ([[0, 1]], [[-4, -4]], 0, 0),
             ([[5, 6, 7]], [[-3, -1, -2]], 0, 1), ([[7, 6, 5]], [[-9, -2, -2]], 0, 1),
             ([[-5], [-2]], [[9], [-1]], 1, 0), ([[-4], [-4]], [[0], [1]], 0, 0),
             ([[-3], [-1], [-2]], [[5], [6], [7]], 1, 0), ([[-9], [-2], [-2]], [[7], [6], [5]], 1, 0)]
    for A, B, i, j in cases:
        s, t, how = solve_meta(A, B, None, {})
        A, B = np.array(A, float), np.array(B, float)
        assert how.startswith("single") and s.tolist() == np.eye(len(A))[i].tolist() and t.tolist() == np.eye(A.shape[1])[j].tolist(), (A, B, s, t)
        assert s @ A @ t >= (A @ t).max() and s @ B @ t >= (s @ B).max(), (A, B, s, t)   # 雙方皆為最佳回應
    dump = os.path.join(out, "p5_timeout", "solver_timeout.json")

    def hang(A, B):                                          # 訊號中斷不了之寫法（迴圈頭即 try）
        while True:
            try:
                pass
            except Exception:                                # noqa: BLE001
                pass
    try:
        solve_meta([[1, 0], [0, 1]], [[1, 0], [0, 1]], dump, {"test": True}, solver=hang, timeout=1)
    except BaseException as e:                               # stop() 之例外型別
        assert "逾時" in str(e), repr(e)
    else:
        raise AssertionError("逾時未停止")
    assert json.load(open(dump))["u_det"] == [[1.0, 0.0], [0.0, 1.0]]
    A, B = [[3, 0], [5, 1]], [[3, 5], [0, 1]]                # 子行程路徑之結果 ＝ 直接呼叫 psro.solve
    x, y = solve_meta(A, B, dump, {}), P.solve(np.array(A, float), np.array(B, float))
    assert np.array_equal(x[0], y[0]) and np.array_equal(x[1], y[1]) and x[2] == y[2], (x, y)
    return len(cases)


class Run:
    def __init__(self, a, cfg, folds=FOLDS, tseeds=TSEEDS):
        self.out, self.cfg, self.folds, self.tseeds = os.path.abspath(a.out), cfg, list(folds), list(tseeds)
        self.lines = [(arm, f, t) for arm in ARMS for f in self.folds for t in self.tseeds]
        counter = mp.Value("i", 0)
        self.pool = mp.Pool(a.workers, initializer=init, initargs=(counter, a.e31, a.e32))
        setup(a.e31, a.e32)

    def ldir(self, line):
        return os.path.join(self.out, "lines", "{}_f{}_t{}".format(*line))

    def phase(self, name, fn, jobs):
        t = time.time()
        if jobs:
            S1.guarded(self.pool, fn, jobs)
        with open(os.path.join(self.out, "phases.jsonl"), "a") as f:
            f.write(json.dumps({"phase": name, "jobs": len(jobs), "secs": time.time() - t}) + "\n")
        print(f"[{name}] {len(jobs)} jobs {time.time() - t:.0f} s", flush=True)

    def state(self, line):
        p = os.path.join(self.ldir(line), "state.json")
        if os.path.exists(p):
            return json.load(open(p))
        d = start_det(*line)
        return {"line": line, "round": 0, "D": [d], "A": [scripted(*s) for s in A0[self.cfg["a0"]]],
                "adopted": [d], "payoff": {}, "history": []}

    def save(self, st):
        S1.write(os.path.join(self.ldir(st["line"]), "state.json"), st)

    def fill(self, states, tag):
        jobs = []
        for st in states:
            fold = st["line"][1]
            for d in st["D"]:
                for a in st["A"]:
                    key = f"{d['name']}|{a['name']}"
                    if key not in st["payoff"]:
                        jobs.append({"path": os.path.join(self.ldir(st["line"]), "payoff", key + ".json"), "fold": fold, "det": d, "atk": a, "key": key})
        self.phase(tag, payoff_job, jobs)
        by = {tuple(st["line"]): st for st in states}
        for j in jobs:
            x = json.load(open(j["path"]))
            line = os.path.basename(os.path.dirname(os.path.dirname(j["path"]))).split("_")
            by[line[0], int(line[1][1:]), int(line[2][1:])]["payoff"][j["key"]] = {"u_det": x["u_det"], "u_atk": x["u_atk"]}

    def solve(self, st):
        M = lambda k: np.array([[st["payoff"][f"{d['name']}|{a['name']}"][k] for a in st["A"]] for d in st["D"]])
        order = {"order_D": [d["name"] for d in st["D"]], "order_A": [a["name"] for a in st["A"]]}
        A, B = M("u_det"), M("u_atk")
        dump = os.path.join(self.ldir(st["line"]), "solver_timeout.json")
        s, t, how = solve_meta(A, B, dump, dict(order, line=list(st["line"]), round=st["round"]))
        st["sigma"] = dict(order, D=s.tolist(), A=t.tolist(), solver=how)
        return A, B

    def atk_jobs(self, st, r, role, indices, mx, every):
        arm, fold, t = st["line"]
        dets = support(st["D"], st["sigma"]["D"])
        return [{"path": os.path.join(self.ldir(st["line"]), f"r{r}", f"{role}{a}.json"), "fold": fold, "dets": dets,
                 "seed": L.seed(fold, t, r, a, role), "max": mx, "every": every, "a": a} for a in indices]

    def rounds(self):
        c = self.cfg
        states = [self.state(x) for x in self.lines]
        new = [s for s in states if s["round"] == 0]
        self.fill(new, "round0 payoff")
        for st in new:
            self.solve(st)
            st["round"] = 1
            self.save(st)
        for r in range(1, c["K"] + 1):
            cur = [s for s in states if s["round"] == r]
            if not cur:
                continue
            atk = {tuple(s["line"]): self.atk_jobs(s, r, "atk", range(c["att_seeds"]), c["br_max"], c["br_every"]) for s in cur}
            self.phase(f"r{r} attacker", atk_job, [j for v in atk.values() for j in v])
            ljobs, rjobs, dj = [], [], {}
            for st in cur:
                arm, fold, t = st["line"]
                j = {"path": os.path.join(self.ldir(st["line"]), f"r{r}", "def.json"), "fold": fold, "t": t, "round": r,
                     "opps": support(st["A"], st["sigma"]["A"]), "history": st["adopted"], "include_previous": c["include_previous"], "arm": arm}
                if arm == "L":
                    ljobs.append(dict(j, seed=L.seed(fold, t, r, 0, "def"), max=c["l_cap"], every=c["l_every"]))
                else:
                    rjobs.append(dict(j, shortlist=c["r_shortlist"]))
                dj[tuple(st["line"])] = j["path"]
            self.phase(f"r{r} defender", def_job, ljobs + rjobs)            # L 較久者先送
            old = {}
            for st in cur:
                arm, fold, t = key = tuple(st["line"])
                res = [json.load(open(j["path"])) for j in atk[key]]
                best = max(range(len(res)), key=lambda i: (res[i]["score"], -i))
                st["A"] = st["A"] + [{"name": f"A_{arm}_f{fold}t{t}_r{r}", "kind": "ppo", "path": res[best]["model"], "round": r}]
                x = json.load(open(dj[key]))
                ad = x["adopted"]
                st["adopted"] = st["adopted"] + [ad]
                if x["updated"] and x["fallback"] is None and ident(ad) not in {ident(d) for d in st["D"]}:
                    st["D"] = st["D"] + [ad]                 # 只有本輪新選出之防禦入池（沿用／回退不入池）
                old[key] = (dict(st["sigma"]), best, [y["score"] for y in res], x)
            self.fill(cur, f"r{r} payoff")
            for st in cur:
                sig, best, scores, x = old[tuple(st["line"])]
                s_old, t_old = np.array(sig["D"]), np.array(sig["A"])
                nD, nA = len(s_old), len(t_old)
                A, B = self.solve(st)
                gA = max(0.0, float(s_old @ B[:nD, nA] - s_old @ B[:nD, :nA] @ t_old))
                gD = max(0.0, float(A[-1, :nA] @ t_old - s_old @ A[:nD, :nA] @ t_old)) if len(st["D"]) > nD else 0.0
                st["history"].append({"round": r, "gain_atk": gA, "gain_det": gD, "nashconv": gA + gD, "best_atk_seed": best,
                                      "atk_scores": scores, "base_atk": float(s_old @ B[:nD, :nA] @ t_old),
                                      "sigma_prev": sig, "sigma_new": st["sigma"], "adopted": st["adopted"][-1]["name"],
                                      "src_round": st["adopted"][-1]["src_round"], "updated": x["updated"] and x["fallback"] is None,
                                      "fallback": x["fallback"], "explore": gA <= c["eps_atk"]})
                st["round"] = r + 1
                self.save(st)
        todo = []
        for st in states:                                    # §3 探索不足檢查：另 2 種子、步數加倍；不入池、不改 σ
            for h in st["history"]:
                if h["explore"]:
                    base = dict(st, D=st["D"][:len(h["sigma_prev"]["D"])], sigma=h["sigma_prev"])
                    todo += self.atk_jobs(base, h["round"], "explore", (0, 1), 2 * c["br_max"], c["br_every"])
        self.phase("explore", atk_job, todo)
        return states

    # ------------------------------------------------------------------ 最終評估
    def final(self):
        c = self.cfg
        states = {tuple(x): self.state(x) for x in self.lines}
        if any(s["round"] != c["K"] + 1 for s in states.values()):
            stop("尚有線未完成 K 輪")
        manifest = os.path.join(self.out, "final_manifest.json")
        if not os.path.exists(manifest):                     # 讀保留 seed 前寫定
            files = sorted(glob.glob(os.path.join(self.out, "lines", "**", "*"), recursive=True))
            S1.write(manifest, {os.path.relpath(p, self.out): md5(p) for p in files if os.path.isfile(p)})
        for rel, h in json.load(open(manifest)).items():
            if md5(os.path.join(self.out, rel)) != h:
                stop(f"凍結清單不符 {rel}")
        jobs = {}
        for f in self.folds:
            for t in self.tseeds:
                for arm in ("L", "R", "D0"):
                    if arm == "D0":
                        dets = [(1.0, dict(FLOOR))]
                    else:
                        st = states[arm, f, t]
                        dets = support(st["D"], st["sigma"]["D"])
                    jobs[arm, f, t] = [{"path": os.path.join(self.out, "exploit", f"{arm}_f{f}_t{t}", f"x{a}.json"), "fold": f, "dets": dets,
                                        "seed": L.seed(f, t, c["K"] + 1, a, "exploit"), "max": 2 * c["br_max"], "every": c["br_every"], "a": a}
                                       for a in range(c["att_seeds"])]
        pure = {k: [dict(j, path=j["path"].replace(os.sep + "exploit" + os.sep, os.sep + "exploit_pure" + os.sep), reward="pure")
                    for j in v] for k, v in jobs.items()}        # 同種子、同步數、同存檔間隔，只換獎勵與選模分數
        self.phase("exploiter", atk_job, [j for v in jobs.values() for j in v])
        self.phase("pure exploiter", atk_job, [j for v in pure.values() for j in v])
        ev = []
        for f in self.folds:
            for t in self.tseeds:
                arms = {"D0": {"mix": [(1.0, dict(FLOOR))], "last": dict(FLOOR)}}
                atks = [dict(scripted(*s), source="scripted:in_pool" if s in A0[c["a0"]] else "scripted:unknown") for s in UNKNOWN]
                for arm in ARMS:
                    st = states[arm, f, t]
                    arms[arm] = {"mix": support(st["D"], st["sigma"]["D"]), "last": st["adopted"][-1],
                                 "updates": sum(h["updated"] for h in st["history"])}
                    atks += [dict(a, source=f"pool:{arm}") for a in st["A"] if a["kind"] == "ppo"]
                for arm in ("L", "R", "D0"):
                    for j in jobs[arm, f, t]:
                        x = json.load(open(j["path"]))
                        atks.append({"name": f"X_{arm}_f{f}t{t}_a{j['a']}", "kind": "ppo", "path": x["model"], "source": f"exploit:{arm}", "a": j["a"]})
                    for j in pure[arm, f, t]:
                        x = json.load(open(j["path"]))
                        atks.append({"name": f"Y_{arm}_f{f}t{t}_a{j['a']}", "kind": "ppo", "path": x["model"], "source": f"pure:{arm}", "a": j["a"]})
                dets = {d["name"]: d for v in arms.values() for d in [x for _, x in v["mix"]] + [v["last"]] + [dict(FLOOR)]}
                for name, d in dets.items():
                    for a in [None] + atks:
                        an = "clean" if a is None else a["name"]
                        ev.append({"path": os.path.join(self.out, "eval", f"f{f}_t{t}", f"{name}|{an}.json"), "fold": f, "det": d, "atk": a,
                                   "record": bool(a and a["source"].startswith("exploit:"))})
                S1.write(os.path.join(self.out, "eval", f"f{f}_t{t}", "index.json"),
                         {"fold": f, "t": t, "held": FILES[f], "arms": arms, "attackers": atks})
        self.phase("held-out evaluation", eval_job, ev)


def eval_job(j):
    if done(j["path"]):
        return
    held = P._W["ds"].files[j["fold"]]
    t0 = time.time()
    res, used = isolated(lambda: counts(load_det(j["det"]), held, None, load_atk(j["atk"]), j["record"], fixed=True), {held}, None, j["path"])
    S1.write(j["path"], dict(res, job=j, opened=used, secs=time.time() - t0))


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def load_config(path):
    cfg = json.load(open(path))
    missing = [k for k in CHOICES if cfg.get(k) is None]
    if missing:
        stop(f"設定檔有未定項目（須使用者確認後填入）：{missing}")
    bad = {k: cfg.get(k) for k, v in FIXED.items() if cfg.get(k) != v}
    if bad or cfg["a0"] not in A0 or cfg["cap_basis"] not in ("clean", "clean+exploiter"):
        stop(f"設定檔與已確認值不符或值不合法：{bad or cfg}")
    if "exploit_max" in cfg or cfg["br_max"] % cfg["br_every"] or cfg["l_cap"] % cfg["l_every"] or cfg["r_shortlist"] < 1:
        stop(f"步數設定不合法（利用者步數固定為 2 × br_max，不另設）：{cfg}")
    return cfg


def files_list(e31, e32):
    setup(e31, e32)
    FILES[:] = P._W["ds"].files


def start_run(a, cfg, **kw):
    os.makedirs(a.out, exist_ok=True)
    cp = os.path.join(a.out, "config.json")
    if os.path.exists(cp):
        if json.load(open(cp)) != cfg:
            stop("輸出目錄之設定與本次不同")
    else:
        S1.write(cp, cfg)
    files_list(a.e31, a.e32)
    return Run(a, cfg, **kw)


# ---------------------------------------------------------------------------- 彙整（§5）
def report(a):
    cfg = json.load(open(os.path.join(a.out, "config.json")))
    n_x = cfg["att_seeds"]
    rows = {}
    for f in FOLDS:
        for t in TSEEDS:
            d = os.path.join(a.out, "eval", f"f{f}_t{t}")
            idx = json.load(open(os.path.join(d, "index.json")))
            load = lambda det, atk: json.load(open(os.path.join(d, f"{det}|{atk}.json")))
            X = {(x["source"].split(":")[1], x["a"]): x["name"] for x in idx["attackers"] if x["source"].startswith("exploit:")}
            sup = {arm: [(x["name"], p) for p, x in v["mix"]] for arm, v in idx["arms"].items()}
            runs = {(arm, det, k): load(det, X[arm, k])["lure"] for arm in sup for det, _ in sup[arm] for k in range(n_x)}
            common, rates = L.common_lure(runs)
            own = {r: (sum(v.values()) / len(v) if v else None) for r, v in runs.items()}
            row = {"held": idx["held"], "common_windows": len(common), "arms": {}}
            for arm in sup:
                m = lambda atk, dets: L.weighted([(p, load(det, atk)["counts"]) for det, p in dets])
                excess = {}
                bases = [("clean", "clean")] + [(f"x{k}", X[arm, k]) for k in range(n_x)]
                for tag, atk in bases:
                    x, d0 = m(atk, sup[arm]), m(atk, [("D0", 1.0)])
                    excess[tag] = {q: x[q] - d0[q] for q in ("clean_rej", "clean_nontrust")}
                row["arms"][arm] = {**L.arm_E(rates, sup[arm], n_x)(arm), "E_own": L.arm_E(own, sup[arm], n_x)(arm),
                                    "excess": excess,
                                    "updates": idx["arms"][arm].get("updates"), "support": sup[arm]}
            cross = {}
            for arm, v in idx["arms"].items():
                for tag, dets in (("mix", sup[arm]), ("last", [(v["last"]["name"], 1.0)])):
                    for x in idx["attackers"]:
                        res = [(p, load(det, x["name"])) for det, p in dets]
                        get = lambda num, den, part="counts": sum(p * L.ratio(r[part], num, den) for p, r in res)
                        cross[f"{arm}|{tag}|{x['name']}"] = {
                            "source": x["source"], "score": get("det_R_all", "det_n_all"), "flag": get("tam_nontrust", "tam_n"),
                            "clean_nontrust": get("clean_nontrust", "clean_n"), "lure": get("lure", "lure_opp"),
                            "regret_post": get("post_regret", "post_choice", "steer"), "noadm_post": get("post_noadm", "post_win", "steer"),
                            "hold_clean": get("clean_hold", "clean_n")}
            row["cross"] = cross
            for tag, pre in (("stealth", "exploit:"), ("pure", "pure:")):      # 併報；§5 判定仍用上方之舊 E
                Xk = {(x["source"].split(":")[1], x["a"]): x["name"] for x in idx["attackers"] if x["source"].startswith(pre)}
                row["E_all_" + tag] = pure_block(sup, Xk, load, n_x)
            rows[f, t] = row

    def judge(ts):
        per = {}
        for f in FOLDS:
            sel = [rows[f, t] for t in ts]
            cell = {}
            for arm in ("L", "R", "D0"):
                tags = [g for g in sel[0]["arms"][arm]["excess"] if cfg["cap_basis"] != "clean" or g == "clean"]
                ex = {f"{g}|{q}": statistics.fmean(r["arms"][arm]["excess"][g][q] for r in sel)
                      for g in tags for q in ("clean_rej", "clean_nontrust")}
                Es = [r["arms"][arm]["E"] for r in sel]
                cell[arm] = {"ok": all(v <= L.TOL for v in ex.values()), "E": None if None in Es else statistics.fmean(Es), "excess": ex}
            per[sel[0]["held"]] = cell
        return dict(L.verdict(per, cfg["margin"]), per_seed=per)
    lines = {}
    for arm in ARMS:
        for f in FOLDS:
            for t in TSEEDS:
                d = os.path.join(a.out, "lines", f"{arm}_f{f}_t{t}")
                st = json.load(open(os.path.join(d, "state.json")))
                for h in st["history"]:
                    if h["explore"]:
                        g = [json.load(open(os.path.join(d, f"r{h['round']}", f"explore{j}.json")))["score"] - h["base_atk"] for j in (0, 1)]
                        h["explore_gains"], h["explore_result"] = g, "探索不足" if max(g) > cfg["eps_atk"] else "未找到"
                lines[f"{arm}_f{f}_t{t}"] = {"updates": sum(h["updated"] for h in st["history"]), "history": st["history"],
                                             "adopted": st["adopted"]}
    out = {"post_hoc_design": True, "development_data": True, "config": cfg, "lines": lines, "main": judge(TSEEDS),
           "by_train_seed": {t: judge([t]) for t in TSEEDS}, "rows": {f"f{f}_t{t}": v for (f, t), v in rows.items()}}
    json.dump(out, open(os.path.join(a.out, "report.json"), "w"), indent=1)
    v = out["main"]
    print(v["verdict"], "| L better", v["L_better_seeds"], "R not worse", v["R_not_worse_seeds"], "| no arm below D0", v["no_arm_below_D0"])
    print("by training seed", {t: x["verdict"] for t, x in out["by_train_seed"].items()})
    for arm in ARMS:
        print(arm, "actual update rounds", dict(sorted(collections.Counter(x["updates"] for k, x in lines.items() if k[0] == arm).items())))
    for h, c in v["per_seed"].items():
        print(" ", h, {arm: (x["ok"], round(x["E"], 4)) for arm, x in c.items()})


# ---------------------------------------------------------------------------- 檢查
def p1(fold):
    """起點重現 E32（沿用 K-2）；本程式之 counts ＝ defender_pair.counts"""
    n = S1.k2(fold)
    held = P._W["ds"].files[fold]
    drift = scripted("drift", 0.01)
    for arm in ("L", "R", "D0"):
        d = dict(FLOOR) if arm == "D0" else start_det(arm, fold, fold % 3)
        a = counts(load_det(d), held, None, load_atk(drift))
        b = D.counts(load_det(d), held, None, D.DRIFT)
        bad = R.same_counts(a, b)
        if bad:
            stop(f"P-1 fold {fold} {arm}: {bad}")
    return n


def p2(arm):
    """攻擊者觀測之 [未發布] 欄與判定 one-hot（E30 §2b，C-8），規則與 TL⁺ 兩種對手"""
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    tr, _, held = D.split(0)
    det = load_det(start_det(arm, 0, 0))
    env = E.AttackerEnv(ds, tr, held, [det], [1.0], LEVEL, seed=5)
    obs, _ = env.reset()
    slot, n, nunpub = G.ATK_SLOT[LEVEL], 0, 0
    assert obs.shape == (G.attacker_obs_dim(LEVEL),)
    over = False
    while not over:
        obs, _, over, _, _ = env.step(np.array([-0.2]))
        if over:
            break
        ep = env.ep
        log = {r["k"]: r for r in ep.atk_log}
        for i in range(1, G.K_HIST + 1):
            r = log.get(ep.k - i)
            v = obs[1 + (i - 1) * slot:1 + i * slot]
            if r is None or not r["present"]:
                assert not v.any()
                continue
            unpub = r["pub"] >= ep.k
            assert v[-1] == float(unpub) and (not unpub or not v[G.ATK_BASE:-1].any()), (ep.k, i, v)
            n += 1; nunpub += unpub
    return n, nunpub


def p4(rep_dir):
    j = {"fold": 0, "dets": [(1.0, start_det("L", 0, 0))], "seed": L.seed(0, 0, 7, 0, "exploit"), "max": 20480, "every": 20480, "a": 0}
    atk_job(dict(j, path=os.path.join(rep_dir, "x.json")))
    return os.path.join(rep_dir, "x", "best.zip")


def n_checks(_):
    """N-1：固定輸入序列下，環境獎勵總和 = 重放計得之成功誘導數（逐 episode），分母相同；快取路徑之 pure_score 同值。
    N-3：任何節點皆非 trusted（無決策）→ 獎勵 0、decided 0，分母不減。人工例核對 pure_hit。"""
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    tr, _, held = D.split(0)
    STAY = D.STAY

    class NoneTrusted:
        det_mode, obs_plus, name = "TL", False, "none_trusted"

        def __call__(self, ep, j):
            return STAY * 3 + 1 if ep.mask_th(j)[STAY * 3 + 1] else STAY * 3

    class Replay:
        name = "replay"

        def __init__(self, rec):
            self.rec = rec

        def multiplier(self, ep):
            return self.rec.get(ep.k)

    class Fake:
        atk = 3
    for ch, opt, want in ((3, 2, 1), (3, 3, 0), (2, 5, 0), (None, 2, 0)):
        f = Fake(); f.last_steer = (ch, opt, 0.0, 4, {})
        assert pure_hit(f) == want, (ch, opt)
    out, rng = [], np.random.default_rng(11)
    dets = [load_det(FLOOR), load_det(start_det("L", 0, 0)), load_det(start_det("R", 0, 0)), NoneTrusted()]
    for det in dets:
        env = pure_env_class()(ds, tr, held, [det], [1.0], LEVEL, seed=7)
        total = hits = 0
        for _ in range(3):
            _, info = env.reset()
            done, rew = False, 0.0
            while not done:
                _, r, done, _, _ = env.step(rng.uniform(-1, 0.2, 1))
                assert r in (0.0, 1.0)
                rew += r
            rec = {k: v for k, v in env.ep.a_hist.items()}
            sd = ds.get(str(info["seed"]), held)
            ep, c = E.new_episode(sd, info["cell"]), collections.Counter()
            ep.det_mode, ep.obs_plus = getattr(det, "det_mode", "F"), getattr(det, "obs_plus", False)
            while ep.k < sd.n:
                G.step_window(ep, det, rec.get(ep.k))
                fixed_add(c, ep)
            want_n = sum(len(sd.truth[k]) >= 2 for k in range(sd.t0, sd.n))
            assert rew == c["lure_all"] and c["n"] == want_n and rew / want_n == c["lure_all"] / c["n"], (det.name, rew, dict(c), want_n)
            if isinstance(det, NoneTrusted):
                assert rew == 0 and c["decided"] == 0 and c["n"] > 0, (rew, dict(c))
            total += c["n"]; hits += c["lure_all"]
        out.append((getattr(det, "name", "?"), int(hits), int(total)))
    # 快取路徑（訓練選模用）＝ counts 路徑（最終評估用）
    P._W["cache"] = G.T0Cache(maxsize=1024)
    atk = Replay({k: 0.6 for k in range(ds.get(tr[0], held).t0, 400)})
    for det in dets[:3]:
        c = counts(det, tr[0], held, atk, fixed=True)["fixed"]
        assert pure_score(atk, [(1.0, FLOOR if det is dets[0] else start_det("L" if det is dets[1] else "R", 0, 0))], tr[:1], held) == c["lure_all"] / c["n"], c
    return out


def p4_pure(rep_dir):
    j = {"fold": 0, "dets": [(1.0, start_det("L", 0, 0))], "seed": L.seed(0, 0, 7, 0, "exploit"), "max": 20480, "every": 20480, "a": 0, "reward": "pure"}
    atk_job(dict(j, path=os.path.join(rep_dir, "x.json")))
    return os.path.join(rep_dir, "x", "best.zip")


def check(a):
    import torch
    files_list(a.e31, a.e32)
    for bad in ((int(FILES[0]), FILES[1]), (FILES[0], int(FILES[1]))):
        try:
            P._W["ds"].get(*bad)
        except RuntimeError as e:
            assert "seed 須為文字" in str(e), e
        else:
            raise AssertionError("數字 seed 未停止")
    print("N-5 passed (integer seeds are refused)", flush=True)
    for A, B in (([[1, -1], [-1, 1]], [[-1, 1], [1, -1]]), ([[3, 0], [5, 1]], [[3, 5], [0, 1]])):
        s, t, _ = P.solve(np.array(A, float), np.array(B, float))
        want = [0.5, 0.5] if A[0][0] == 1 else [0.0, 1.0]
        assert np.allclose(s, want) and np.allclose(t, want), (s, t)
    n1 = p5_single(a.out)
    print(f"P-5 passed (2x2 known solutions; {n1} single-strategy cases; timeout path)", flush=True)
    counter = mp.Value("i", 0)
    with mp.Pool(a.workers, initializer=init, initargs=(counter, a.e31, a.e32)) as pool:
        n = sum(pool.map(p1, FOLDS, chunksize=1))
        print(f"P-1 passed: {n} evaluations equal E32; counts() equals defender_pair.counts", flush=True)
        r = pool.map(p2, ARMS, chunksize=1)
        print("P-2 passed: (history slots, unpublished slots) rule/TL+", r, flush=True)
        w = pool.map(p4, [os.path.join(a.out, "p4a"), os.path.join(a.out, "p4b")], chunksize=1)
        nres = pool.apply(n_checks, (0,))
        print("N-1, N-3 passed: (detector, successful lures, fixed windows)", len(nres), "detectors", flush=True)
        wp = pool.map(p4_pure, [os.path.join(a.out, "p4pa"), os.path.join(a.out, "p4pb")], chunksize=1)
    from stable_baselines3 import PPO
    x, y = (PPO.load(p, device="cpu").policy.state_dict() for p in w)
    assert x.keys() == y.keys() and all(torch.equal(x[k], y[k]) for k in x)
    print("P-4 passed", flush=True)
    x, y = (PPO.load(p, device="cpu").policy.state_dict() for p in wp)
    assert x.keys() == y.keys() and all(torch.equal(x[k], y[k]) for k in x)
    print("P-4 (pure reward) passed", flush=True)
    a2 = argparse.Namespace(**dict(vars(a), out=os.path.join(a.out, "mini")))
    run = start_run(a2, dict(TRIAL), folds=[0, 1], tseeds=[0])
    states = run.rounds()
    run.final()
    run.pool.close(); run.pool.join()
    print("P-3 passed (every job asserts the seeds it opens)", flush=True)
    base = os.path.join(a2.out, "lines")
    for f in (0, 1):
        for k in range(TRIAL["att_seeds"]):
            u, v = (json.load(open(os.path.join(base, f"{arm}_f{f}_t0", "r1", f"atk{k}.json"))) for arm in ARMS)
            assert u["job"]["seed"] == v["job"]["seed"] and u["curve"][-1][0] == v["curve"][-1][0], (f, k)
    print("P-7 passed", flush=True)
    for f in (0, 1):                                          # N-4：小流程之兩種利用者皆有評估，彙整函式與原始計數一致
        d = os.path.join(a2.out, "eval", f"f{f}_t0")
        idx = json.load(open(os.path.join(d, "index.json")))
        load = lambda det, atk: json.load(open(os.path.join(d, f"{det}|{atk}.json")))
        sup = {arm: [(x["name"], p) for p, x in v["mix"]] for arm, v in idx["arms"].items()}
        for pre in ("exploit:", "pure:"):
            X = {(x["source"].split(":")[1], x["a"]): x["name"] for x in idx["attackers"] if x["source"].startswith(pre)}
            assert len(X) == 3 * TRIAL["att_seeds"], (pre, len(X))
            blk = pure_block(sup, X, load, TRIAL["att_seeds"])
            assert all(0 <= v["E_all"] <= 1 for v in blk.values())
            for arm in sup:
                for det, _ in sup[arm]:
                    r = load(det, X[arm, 0])
                    assert r["fixed"]["lure_all"] == (sum(r["lure"].values()) if "lure" in r else r["fixed"]["lure_all"]), (arm, det)
    print("N-4 passed", flush=True)
    setup(a.e31, a.e32)                                       # P-8：加權指標 ＝ psro._val_score（獨立路徑）；回退重檢 ＝ 直接評估
    P.DET_KEYS = ("det_R_all", "det_n_all")
    st = next(s for s in states if tuple(s["line"]) == ("L", 0, 0))
    tr, val, held = D.split(0)
    opps = support(st["A"], st["sigma"]["A"])
    d = {"name": "p8", "kind": "tl", "path": S1.resume_point(0, 0)[0]}
    mine = mix_metrics(load_det(d), opps, [val], held)
    sc, frr, ntr = P._val_score("det", model(d["path"], "tl"), [val], held, [load_atk(x) for _, x in opps], [p for p, _ in opps],
                                "TL", with_frr=True, obs_plus=True)
    assert np.allclose([mine["score"], mine["clean_rej"], mine["clean_nontrust"]], [sc, frr, ntr], atol=1e-12, rtol=0), (mine, sc, frr, ntr)
    history = st["adopted"] + [d]
    d0 = sel_metrics(load_det(FLOOR), opps, [val], held)
    _, info = choose([], d0, history, opps, val, held, True)
    byname = {x["name"]: x for x in history}
    for e in info["fallback"]:
        direct = sel_metrics(load_det(byname[e["name"]]), opps, [val], held)
        assert e["metrics"] == direct and e["ok"] == L.eligible(direct, d0), (e, direct)
    print("P-8 passed", flush=True)
    print("ALL CHECKS PASSED", flush=True)


def timing(a):
    """P-6：1 輪、1 fold、1 訓練 seed、縮小步數走完整流程；只輸出時間與記憶體"""
    run = start_run(a, dict(TRIAL), folds=[0], tseeds=[0])
    t = time.time()
    run.rounds()
    run.final()
    run.pool.close(); run.pool.join()
    secs = collections.defaultdict(list)
    for p in glob.glob(os.path.join(a.out, "**", "*.json"), recursive=True):
        x = json.load(open(p))
        if isinstance(x, dict) and "secs" in x:
            rel = os.path.relpath(p, a.out)
            kind = os.path.splitext(os.path.basename(p))[0].rstrip("0123456789")
            if "/payoff/" in p:
                kind = "payoff"
            elif rel.startswith(("eval", "exploit")):
                kind = rel.split(os.sep)[0]
            elif kind == "def":
                kind = "def_" + rel.split(os.sep)[1][0]
            secs[kind].append({k: v for k, v in x.items() if k.startswith("secs")})
    out = {"wall": time.time() - t, "phases": [json.loads(l) for l in open(os.path.join(a.out, "phases.jsonl"))],
           "jobs": {k: {q: [min(r[q] for r in v), statistics.fmean(r[q] for r in v), max(r[q] for r in v)] for q in v[0]} | {"n": len(v)}
                    for k, v in secs.items()}}
    S1.write(os.path.join(a.out, "timing.json"), out)
    print(json.dumps(out, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "timing", "run", "final", "report"]); ap.add_argument("out")
    ap.add_argument("--e31"); ap.add_argument("--e32"); ap.add_argument("--config"); ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args()
    P.DET_KEYS = ("det_R_all", "det_n_all")
    if a.cmd != "report" and not (a.e31 and a.e32):
        sys.exit("須給 --e31、--e32")
    if a.cmd in ("check", "timing") and os.path.exists(a.out):
        sys.exit("輸出目錄已存在則停")
    if a.cmd == "report" and os.path.exists(os.path.join(a.out, "report.json")):
        sys.exit("拒絕覆寫 report.json")
    if a.cmd == "check":
        os.makedirs(a.out)
        check(a)
    elif a.cmd == "timing":
        timing(a)
    elif a.cmd == "run":
        if not a.config:
            sys.exit("須給 --config")
        run = start_run(a, load_config(a.config))
        run.rounds()
        run.pool.close(); run.pool.join()
        print("DONE rounds", flush=True)
    elif a.cmd == "final":
        run = start_run(a, load_config(os.path.join(a.out, "config.json")))
        run.final()
        run.pool.close(); run.pool.join()
        print("DONE final", flush=True)
    else:
        report(a)


if __name__ == "__main__":
    main()
