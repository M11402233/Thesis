# -*- coding: utf-8 -*-
"""psro.py — E19 v2 §3a 之 PSRO 驅動程式。

策略池：偵測端 D0 = 規則版（下限）；攻擊者 A0 = ×0.6 階躍、×0.8 階躍、漂移 1 %/秒（R-a）。
每個學習出之池成員 = 8 個 fold 各一之模型（R-b；fold f 以其餘 7 seed 訓練、於 seed f 評估）。
每一輪：報酬表（池中每對於 8 fold 測試 seed × 7 cell 評估，每步平均報酬，跨 episode 合併計）
       → Lemke–Howson（nashpy，初始 label 0；不合法則改 support enumeration 並記錄；R-c）
       → 各自對另一方之混合訓練最佳回應（偵測端 MaskablePPO、攻擊者 PPO）→ 加入池。
停止：NashConv ≤ 0.05 × 第 1 輪之 NashConv（完成總下降量 95 %）或達最大輪數（6）（R-d，2026-11-09）。主張僅為受限賽局之近似均衡。

  --g4-only        只跑 Round 0 之報酬表與 G4（D0 × A0 重現第四章），不訓練
  --det-steps/--atk-steps  每個最佳回應之訓練步數（R-f 學習曲線定案前不得用於正式結果）

輸出：data/results/d30/drl/psro/<level>/t<訓練 seed>/（state.json、models/），可續跑。
用法：ZT_DATASET=d30 ZT_FUSION_ORDER=severity python psro.py --level O-full --train-seed 0 ...
"""
import os
import sys
import json
import time
import argparse
import subprocess
import multiprocessing as mp
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
_DSN = os.environ.get("ZT_DATASET")
PHASE2 = ("d30p", "d30p1")                                    # 第二階段資料集（與 datasets.PHASE2 相同）
HF = _DSN == "d50ph"                                          # E30 §2b：D-50PH ＋ ho_fusion（game_core_hf）
if HF:
    OUT_BASE = os.path.join(ROOT, "data", "results", "d50ph", "drl", "psro_" + os.environ.get("ZT_HF_FUSION", "unset"))
    SEV = None                                               # Round 0 之對照改為 --round0-ref（ref_round0_d50ph.py 之輸出）
elif _DSN in PHASE2:                                         # 第二階段（E30 §8）：D-30P／D-30P1，G4 對步 4–5 之輸出
    OUT_BASE = os.path.join(ROOT, "data", "results", _DSN, "drl", "psro")
    SEV = os.path.join(ROOT, "data", "results", _DSN + "_delay_" + os.environ.get("ZT_DELAY_SOURCE", ""))
else:
    OUT_BASE = os.path.join(ROOT, "data", "results", "d30", "drl", "psro")
    SEV = os.path.join(ROOT, "data", "results", "d30_fusion_order", "severity")
REL_STOP, MAX_ROUNDS = 0.05, 6                              # R-d（2026-11-09）：NashConv ≤ 0.05 × 第 1 輪 NashConv
HP = {"n_steps": 2048, "batch_size": 256, "learning_rate": 3e-4, "n_epochs": 10, "gamma": 0.99,
      "gae_lambda": 0.95, "clip_range": 0.2, "ent_coef": 0.0, "policy": "MlpPolicy (SB3 預設 64×64)"}
A0_SPEC = [("step", 0.60), ("step", 0.80), ("drift", 0.01)]
RQ3_NAME = {("step", 0.60): "step_x0.6", ("step", 0.80): "step_x0.8", ("drift", 0.01): "drift_1pct"}

_W = {}                                                      # 每個工作行程之快取
FOLDS = list(range(8))


def _init_worker():
    import torch
    torch.set_num_threads(1)
    import env_kpm_game as E
    G = E.G                                                  # d50ph → game_core_hf；其餘 → game_core
    _W.update(G=G, E=E, ds=G.DataStore(), cache=G.T0Cache(maxsize=1024), models={})


def _load(strat, fold, role):
    """策略描述 → 可用物件（偵測端：det_policy；攻擊者：具 multiplier 之物件）"""
    G, E = _W["G"], _W["E"]
    if strat["kind"] == "floor":
        return E.FloorDetector()
    if strat["kind"] == "scripted":
        return G.ScriptedAttack(strat["attack"], strat["param"])
    if strat["kind"] == "list":
        return G.ListScript(strat["op"], strat["n"], strat.get("strategy"))
    path = strat["paths"][str(fold)]
    key = (path, role)
    if key not in _W["models"]:
        if strat["kind"] == "maskppo" and os.path.exists(path + ".floor.json"):
            _W["models"][key] = E.FloorDetector()             # E30 §2：無合格存檔（誤拒上限）→ 該 fold 之最佳回應為 F
        elif strat["kind"] == "maskppo":
            from sb3_contrib import MaskablePPO
            _W["models"][key] = E.LearnedDetector(MaskablePPO.load(path, device="cpu"), f"{strat['name']}@f{fold}",
                                                  strat.get("det_mode", "F"), strat.get("obs") == "plus")
        else:
            from stable_baselines3 import PPO
            _W["models"][key] = E.LearnedAttacker(PPO.load(path, device="cpu"), strat["level"], f"{strat['name']}@f{fold}")
    return _W["models"][key]


def _eval_job(args):
    """一個 (偵測端, 攻擊者, fold, split) 之累計 stats。
    split="test"：該 fold 之測試 seed（外層評估；E19 原行為）。
    split="train"：該 fold 之 7 個訓練 seed（anchor 排除測試 seed；內層＝策略選擇用，E30 / 審稿 A2）"""
    dstrat, astrat, fold = args[:3]
    split = args[3] if len(args) > 3 else "test"
    G, E, ds = _W["G"], _W["E"], _W["ds"]
    test = ds.files[fold]
    sds = [ds.get(test)] if split == "test" else [ds.get(f, test) for f in ds.files if f != test]
    det, atk = _load(dstrat, fold, "det"), _load(astrat, fold, "atk")
    tot = {}
    for sd in sds:
        for cell in sd.cells_all:
            ep = _W["cache"].get(sd, cell, det, E.new_episode)
            G.run_episode(ep, det, atk)
            for k, v in ep.stats.items():
                tot[k] = tot.get(k, 0) + v
    return tot


BR_MAX, BR_EVERY = 300_000, 50_000                          # R-f 事後修正（2026-11-09，E19 §2b）
ETA_V2 = 0.05                                               # E30 v2 §V2-1：拉格朗日乘數步長（同 E31 C-TLp／E33 之 η）


def split_v2(fold, files):
    """E30 v2 §V2-2：fold f 之測試 seed = files[f]、驗證 seed = files[(f+1)%8]、訓練 = 其餘 6 個（同 E31）"""
    test, val = files[fold], files[(fold + 1) % len(files)]
    return [x for x in files if x not in (test, val)], val, test


def lag_env_class(E, G):
    """E30 v2 §V2-1：偵測端訓練環境 ＋ 兩個可用性限制項（只作用於乾淨決定）：
    c_nt  = [本決定非 trusted] − [規則版（凍結門檻）同一 (節點, 秒) 非 trusted]
    c_rej = [本決定 rejected]  − [規則版同一 (節點, 秒) rejected]
    r′ = r − λ_nt·c_nt − λ_rej·c_rej；λ 每個 rollout 以 λ ← max(0, λ + η·mean(c)) 更新"""
    class LagDetectorEnv(E.DetectorEnv):
        def _lag_init(self):
            self.lam = [0.0, 0.0]; self.c_sum = [0, 0]; self.c_n = 0

        def step(self, action):
            ep, j = self.ep, self.j
            tam = ep.is_tampered(j)
            d0 = ep.floor_at(j, *G.FROZEN)[0]
            obs, r, done, trunc, info = super().step(action)
            if not tam:
                dec = info["decision"]
                c = (int(dec != "trusted") - int(d0 != "trusted"), int(dec == "rejected") - int(d0 == "rejected"))
                self.c_sum[0] += c[0]; self.c_sum[1] += c[1]; self.c_n += 1
                r = r - self.lam[0] * c[0] - self.lam[1] * c[1]
            return obs, r, done, trunc, info
    return LagDetectorEnv


def lag_callback(env, log):
    from stable_baselines3.common.callbacks import BaseCallback

    class Lam(BaseCallback):
        def _on_step(self):
            return True

        def _on_rollout_end(self):
            if env.c_n:
                g = [env.c_sum[i] / env.c_n for i in (0, 1)]
                env.lam = [max(0.0, env.lam[i] + ETA_V2 * g[i]) for i in (0, 1)]
                log.append([int(self.model.num_timesteps)] + g + list(env.lam) + [env.c_n])
            env.c_sum, env.c_n = [0, 0], 0
    return Lam()


def _eligible(frr, ntr, frr_cap, nt_cap, nt_tol):
    """E30 §2 與 §11（v1.5）之存檔資格：乾淨 rejected 率 ≤ 規則版；給 nt_tol 時另須乾淨不准入率 ≤ 規則版 ＋ nt_tol"""
    return frr <= frr_cap and (nt_tol is None or ntr <= nt_cap + nt_tol)


def _val_score(role, model, train, test, opps, probs, det_mode="F", with_frr=False, obs_plus=False):
    """決定性策略於該 fold 之訓練 seed（全部 cell）對對手混合之期望每步 reward（依機率加權，不抽樣）。
    with_frr（E30 §2 誤拒上限）：另回傳同口徑之乾淨誤拒率（clean_rej／clean_n）與乾淨不准入率（clean_nontrust／clean_n；§11），
    皆依機率加權。model=None → 規則版 D0"""
    G, E, ds = _W["G"], _W["E"], _W["ds"]
    total = frr = ntr = 0.0
    for opp, p in zip(opps, probs):
        R = n = cr = cn = cnt = 0.0
        for f in train:
            sd = ds.get(f, test)
            for cell in sd.cells_all:
                if role == "det":
                    det = E.FloorDetector() if model is None else E.LearnedDetector(model, "val", det_mode, obs_plus)
                    ep = G.run_episode(E.new_episode(sd, cell), det, opp)
                    R += ep.stats[DET_KEYS[0]]; n += ep.stats[DET_KEYS[1]]
                    cr += ep.stats["clean_rej"]; cn += ep.stats["clean_n"]; cnt += ep.stats["clean_nontrust"]
                else:
                    ep = _W["cache"].get(sd, cell, opp, E.new_episode)
                    G.run_episode(ep, opp, E.LearnedAttacker(model, model._zt_level, "val"))
                    R += ep.stats["atk_R"]; n += ep.stats["atk_n"]
        total += p * (R / n if n else 0.0)
        frr += p * (cr / cn if cn else 0.0)
        ntr += p * (cnt / cn if cn else 0.0)
    return (total, frr, ntr) if with_frr else total


def _train_job(args):
    """一個最佳回應之一個 fold：對另一方之混合訓練至多 BR_MAX 步，每 BR_EVERY 步以訓練 seed 驗證，保留最佳存檔"""
    role, fold, opp_pool, sigma, level, br_max, br_every, seed, path = args[:9]
    det_mode = args[9] if len(args) > 9 else "F"
    obs_plus = len(args) > 10 and args[10] == "plus"
    nt_tol = args[11] if len(args) > 11 else None           # §11（v1.5）：乾淨不准入上限之容許差；None ＝ 不啟用（v1.4 行為）
    v2 = len(args) > 12 and bool(args[12])                  # E30 v2：限制項訓練 ＋ 驗證 seed 選模
    if os.path.exists(path + ".zip") or os.path.exists(path + ".floor.json"):
        return path
    E, ds = _W["E"], _W["ds"]
    test = ds.files[fold]
    train = [f for f in ds.files if f != test]
    if v2:
        train, val, _ = split_v2(fold, ds.files)
        sel = [val]                                          # 選模（分數與兩個上限）只看驗證 seed
    else:
        sel = train
    opps = [_load(s, fold, "atk" if role == "det" else "det") for s in opp_pool]
    keep = [i for i, p in enumerate(sigma) if p > 0]
    opps, probs = [opps[i] for i in keep], [sigma[i] for i in keep]
    probs = list(np.asarray(probs) / sum(probs))
    lam_log, cb = [], None
    if role == "det":
        from sb3_contrib import MaskablePPO
        cls = lag_env_class(E, _W["G"]) if v2 else E.DetectorEnv
        env = cls(ds, train, test, opps, probs, seed=seed, det_mode=det_mode, obs_plus=obs_plus)
        if v2:
            env._lag_init()
            cb = lag_callback(env, lam_log)
        algo = MaskablePPO
    else:
        from stable_baselines3 import PPO
        env = E.AttackerEnv(ds, train, test, opps, probs, level, seed=seed)
        env.t0_cache = _W["cache"]
        algo = PPO
    hp = {k: v for k, v in HP.items() if k != "policy"}
    m = algo("MlpPolicy", env, seed=seed, verbose=0, device="cpu", **hp)
    m._zt_level = level
    os.makedirs(os.path.dirname(path), exist_ok=True)
    cap = role == "det" and (det_mode != "F" or nt_tol is not None)   # E30 §2：乾淨誤拒率 ≤ 規則版；§11：F 亦適用
    frr_F, nt_F = _val_score("det", None, sel, test, opps, probs, with_frr=True)[1:] if cap else (None, None)
    curve, best = [], (-np.inf, None)
    while m.num_timesteps < br_max:
        m.learn(br_every, reset_num_timesteps=False, callback=cb)
        if cap:
            sc, frr, ntr = _val_score(role, m, sel, test, opps, probs, det_mode, with_frr=True, obs_plus=obs_plus)
            curve.append([int(m.num_timesteps), sc, frr] + ([ntr] if nt_tol is not None else []))
            if not _eligible(frr, ntr, frr_F, nt_F, nt_tol):
                continue
        else:
            sc = _val_score(role, m, sel, test, opps, probs)
            curve.append([int(m.num_timesteps), sc])
        if sc > best[0]:                                     # 同分取較早者
            best = (sc, int(m.num_timesteps))
            m.save(path + "_best_tmp")
    info = {"role": role, "fold": fold, "seed": seed, "curve": curve, "best_step": best[1], "best_score": best[0],
            "opponents": [s["name"] for s in opp_pool], "sigma": sigma, "det_mode": det_mode if role == "det" else None,
            "frr_cap_F": frr_F}
    if nt_tol is not None:
        info.update(nontrust_cap_D0=nt_F, nontrust_tol=nt_tol)
    if v2:
        info.update(v2=True, train_seeds=[os.path.basename(x) for x in train], select_seeds=[os.path.basename(x) for x in sel],
                    lambda_log=lam_log)
    if best[1] is None:                                      # 無合格存檔（僅 cap 時可能）→ F
        assert cap
        json.dump(dict(info, fallback="D0（無存檔之乾淨誤拒率 ≤ 規則版" + ("" if nt_tol is None else "，或乾淨不准入率 ≤ 規則版 ＋ 容許差") + "）"),
                  open(path + ".floor.json", "w"), indent=1)
    else:
        os.replace(path + "_best_tmp.zip", path + ".zip")
    json.dump(info, open(path + "_curve.json", "w"), indent=1)
    return path


# ----------------------------------------------------------------------------
DET_KEYS = ("det_R", "det_n")      # E30 T／TL：改為 ("det_R_all", "det_n_all")（main 依 --det-mode 設定）


def summarize(tot):
    g = lambda a, b: (tot.get(a, 0) / tot[b]) if tot.get(b) else None
    return {"u_det": g(*DET_KEYS), "u_atk": g("atk_R", "atk_n"), "TPR_rejected": g("tam_rej", "tam_n"),
            "TPR_nontrusted": g("tam_nontrust", "tam_n"), "clean_false_reject": g("clean_rej", "clean_n"), "clean_nontrusted": g("clean_nontrust", "clean_n"),
            "lure_rate_C_strict": g("lure", "lure_opp"), "behaviour": behaviour(tot),
            "decisions": decision_report(tot), "u_det_keys": list(DET_KEYS), "counts": tot}


def decision_report(tot):
    """審查意見 2：不只看分數，另報 abstain 比例、乾淨資料被擋比例、無法做決策比例（對全部 (節點, 秒)）"""
    g = lambda a, b: (a / b) if b else None
    classes = ("trusted", "low-trust", "rejected", "abstain") + (("hold", "absent") if HF else ())
    cl = {d: tot.get(f"dc_clean_{d}", 0) for d in classes}
    tm = {d: tot.get(f"dc_tam_{d}", 0) for d in cl}
    nc, nt = sum(cl.values()), sum(tm.values())
    nall = nc + nt
    return {"clean": {"n": nc, **{d: g(v, nc) for d, v in cl.items()},
                      "not_admitted": g(nc - cl["trusted"], nc)},          # C_strict 下被擋（= 1 − 可用率）
            "tampered": {"n": nt, **{d: g(v, nt) for d, v in tm.items()}},
            "abstain_share_all": g(cl["abstain"] + tm["abstain"], nall),
            "si_unavailable_share_all": g(tot.get("si_unavail", 0), nall),
            "floor": {k[6:]: g(v, nall) for k, v in tot.items() if k.startswith("floor_")}}


def availability(tot):
    """E30 §2b (3)：hold 之可用性代價（可加總累計量導出；分母為 0 → None）"""
    g = lambda a, b: (tot.get(a, 0) / tot[b]) if tot.get(b) else None
    nh = tot.get("tam_hold", 0) + tot.get("clean_hold", 0)
    pair = tot.get("steer_pair_n", 0)
    return {"hold_rate_clean": g("clean_hold", "clean_n"), "hold_rate_tampered": g("tam_hold", "tam_n"),
            "absent_rate_clean": g("clean_absent", "clean_n"), "absent_rate_tampered": g("tam_absent", "tam_n"),
            "hold_indep_clean": tot.get("hold_indep_clean", 0), "hold_indep_tampered": tot.get("hold_indep_tam", 0),
            "win_any_hold": g("win_any_hold", "win_n"), "win_all_others_hold": g("win_all_others_hold", "win_n"),
            "win_no_admissible": g("win_no_admissible", "win_n"), "win_delayed": g("win_delayed", "win_n"),
            "win_unobservable": g("win_unobservable", "win_n"), "ue_sample_hold": g("ue_hold", "ue_n"),
            "hold_run_lengths": {int(k[8:]): v for k, v in tot.items() if k.startswith("holdrun_")}, "hold_n": nh,
            "steer_nochoice": g("steer_nochoice", "steer_n"), "steer_nochoice_counterfactual": g("steer_nochoice_cf", "steer_n"),
            "steer_regret_pair": (tot.get("steer_reg_pair", 0) / pair) if pair else None,
            "steer_regret_pair_counterfactual": (tot.get("steer_reg_cf_pair", 0) / pair) if pair else None,
            "steer_pair_n": pair,
            "tampered_not_admitted_interception": (1 - tot.get("dc_tam_trusted", 0) / tot["tam_n"]) if tot.get("tam_n") else None}


def behaviour(tot):
    """E30 §4 行為特徵 (m, g, p, L, v)；由可加總累計量導出。無被攻陷窗（f_n = 0）→ None"""
    n = tot.get("f_n", 0)
    if not n:
        return None
    up = {"p_up": tot["f_up"] / n, "p_down": tot["f_down"] / n} if "f_up" in tot else {}
    return {**up, "m": tot["f_sum"] / n, "g": tot["f_abs"] / n, "p": tot["f_act"] / n,
            "L": (tot["f_act"] / tot["f_seg"]) if tot.get("f_seg") else 0.0,
            "v": (tot["f_dv"] / tot["f_dn"]) if tot.get("f_dn") else 0.0, "n": n}


def solve(A, B):
    """一般和雙矩陣：Lemke–Howson（label 0）；不合法則 support enumeration（記錄）"""
    import nashpy as nash
    g = nash.Game(A, B)

    def ok(s, t):
        if s is None or t is None or np.any(np.isnan(s)) or np.any(np.isnan(t)):
            return False
        if np.any(s < -1e-12) or np.any(t < -1e-12) or abs(s.sum() - 1) > 1e-9 or abs(t.sum() - 1) > 1e-9:
            return False
        return (A @ t).max() - s @ A @ t <= 1e-9 and (s @ B).max() - s @ B @ t <= 1e-9
    try:
        s, t = g.lemke_howson(initial_dropped_label=0)
    except Exception:                                        # noqa: BLE001
        s = t = None
    if ok(s, t):
        return s, t, "lemke_howson(label=0)"
    for s, t in g.support_enumeration():
        if ok(s, t):
            return s, t, "support_enumeration(first)"
    raise SystemExit("meta-solver 找不到合法之 Nash 均衡，停止，請回報。")


# E30 §2c：訓練池只含 delay 攻擊。名單腳本為固定之獨立評估組，不進報酬矩陣／meta-solver／NashConv，
# 不作偵測端最佳回應之訓練對手；評估結果逐輪被檢視，故不是最終未接觸之測試集（最終確認用新 seed 4208–4211）。
LIST_PANEL = [("del", 1, "causal_own"), ("del", 4, "causal_own"), ("del", 1, "fixed"), ("fab", 1, None), ("fab", 3, None)]


def initial_attackers():
    return [{"name": f"A0_{k}_{p}", "kind": "scripted", "attack": k, "param": p} for k, p in A0_SPEC]


def list_panel():
    return [{"name": f"E_list_{op}{n}" + (f"_{st}" if st else ""), "kind": "list", "op": op, "n": n, "strategy": st}
            for op, n, st in LIST_PANEL]


def outside_report(tot):
    """E30 §2c：固定評估集合外之列——照常判定，不進原分數；准入、導向選中與影響。"""
    return {k[8:]: v for k, v in tot.items() if k.startswith("outside_")} | {"n": tot.get("outside_n", 0)}


class PSRO:
    def __init__(self, args):
        self.a = args
        base = OUT_BASE + ("_e30" if args.payoff_split == "train" else "") \
            + ("" if args.det_mode == "F" else f"_{args.det_mode}") \
            + ("_plus" if args.obs == "plus" else "") \
            + ("" if args.nontrust_cap is None else "_v15" + ("" if args.nontrust_cap == 0 else f"tol{args.nontrust_cap:g}")) \
            + ("_v2" if args.v2 else "")
        # E30 不與 E19 輸出混用；T／TL／⁺ 各自一目錄；§11（v1.5）之輸出與 v1.4 分開
        self.dir = os.path.join(base, args.level, f"t{args.train_seed}")
        self.state_path = os.path.join(self.dir, "state.json")
        if os.path.exists(self.state_path):
            self.st = json.load(open(self.state_path, encoding="utf-8"))
            if self.st.get("payoff_split", "test") != args.payoff_split:
                raise SystemExit(f"✗ 既有 state 之 payoff_split = {self.st.get('payoff_split', 'test')} ≠ {args.payoff_split}；停止")
            if bool(self.st.get("v2")) != bool(args.v2):
                raise SystemExit("✗ 既有 state 之 v2 旗標不同；停止")
            if self.st.get("det_mode", "F") != args.det_mode:
                raise SystemExit(f"✗ 既有 state 之 det_mode = {self.st.get('det_mode', 'F')} ≠ {args.det_mode}；停止")
            print(f"續跑：{self.state_path}（round {self.st['round']}）")
        else:
            self.st = {"round": 0, "D": [{"name": "D0", "kind": "floor"}],
                       "A": initial_attackers(),
                       "payoff": {}, "history": [], "payoff_split": args.payoff_split, "det_mode": args.det_mode,
                       "v2": bool(args.v2)}
        self.pool = mp.Pool(args.workers, initializer=_init_worker)

    def save(self):
        os.makedirs(self.dir, exist_ok=True)
        tmp = self.state_path + ".tmp"
        json.dump(self.st, open(tmp, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        os.replace(tmp, self.state_path)

    def _fill(self, key, split):
        tab = self.st.setdefault(key, {})
        todo = [(d, a) for d in self.st["D"] for a in self.st["A"] if f"{d['name']}|{a['name']}" not in tab]
        jobs = [(d, a, f, split) for d, a in todo for f in FOLDS]
        t = time.time()
        res = self.pool.map(_eval_job, jobs, chunksize=1)
        for i, (d, a) in enumerate(todo):
            tot = {}
            for r in res[i * len(FOLDS):(i + 1) * len(FOLDS)]:
                for k, v in r.items():
                    tot[k] = tot.get(k, 0) + v
            tab[f"{d['name']}|{a['name']}"] = summarize(tot)
            if HF:                                           # seed 為單位：逐 fold（test split 時 fold = seed）另列
                c = tab[f"{d['name']}|{a['name']}"]
                c["availability"] = availability(tot)
                c["outside_set"] = outside_report(tot)
                if split == "test":
                    c["availability_by_seed"] = {str(4200 + f): availability(res[i * len(FOLDS) + n]) for n, f in enumerate(FOLDS)}
        print(f"  報酬表[{key}／{split} seed]：新增 {len(todo)} 對（{time.time() - t:.0f} s）")

    def fill_payoff(self):
        """payoff ＝ meta-solver／NashConv／下一輪訓練所用之表（選擇用）。
        payoff_split="test"（E19 原行為）：payoff 取自測試 seed，此時測試 seed 參與策略選擇。
        payoff_split="train"（E30）：payoff 取自訓練 seed；另存 payoff_test（測試 seed）僅供評估，程式中無任何選擇讀取它。"""
        if self.a.payoff_split == "train":
            self._fill("payoff", "train")
            self._fill("payoff_test", "test")
        else:
            self._fill("payoff", "test")
        self.save()

    def fill_panel(self):
        """名單評估組（只評估）：每個偵測端純策略 × 每個名單腳本，於各 fold 之測試 seed。寫入 st["list_panel"]。"""
        if not HF:
            return
        tab = self.st.setdefault("list_panel", {})
        todo = [(d, a) for d in self.st["D"] for a in list_panel() if f"{d['name']}|{a['name']}" not in tab]
        jobs = [(d, a, f, "test") for d, a in todo for f in FOLDS]
        t = time.time()
        res = self.pool.map(_eval_job, jobs, chunksize=1)
        for i, (d, a) in enumerate(todo):
            tot = {}
            for r in res[i * len(FOLDS):(i + 1) * len(FOLDS)]:
                for k, v in r.items():
                    tot[k] = tot.get(k, 0) + v
            c = summarize(tot)
            c.update(availability=availability(tot), outside_set=outside_report(tot),
                     availability_by_seed={str(4200 + f): availability(res[i * len(FOLDS) + n]) for n, f in enumerate(FOLDS)})
            tab[f"{d['name']}|{a['name']}"] = c
        print(f"  名單評估組：新增 {len(todo)} 對（{time.time() - t:.0f} s）")
        self.save()

    def matrices(self):
        P = self.st["payoff"]
        A = np.array([[P[f"{d['name']}|{a['name']}"]["u_det"] for a in self.st["A"]] for d in self.st["D"]])
        B = np.array([[P[f"{d['name']}|{a['name']}"]["u_atk"] for a in self.st["A"]] for d in self.st["D"]])
        return A, B

    def g4_hf(self):
        """Round 0 對照（D-50PH）：D0 × 每個初始攻擊者與乾淨資料之整數計數，須等於 ref_round0_d50ph.py 之獨立計算。"""
        ref = json.load(open(self.a.round0_ref, encoding="utf-8"))
        if ref["fusion"] != os.environ["ZT_HF_FUSION"]:
            raise SystemExit(f"✗ round0 對照之融合版本 {ref['fusion']} ≠ {os.environ['ZT_HF_FUSION']}")
        clean = {}
        for r in self.pool.map(_clean_job, FOLDS):
            for k, v in r.items():
                clean[k] = clean.get(k, 0) + v
        got = {"clean": clean}
        for a in self.st["A"]:
            if a["name"].startswith("A0"):
                got[a["name"]] = self.st.get("payoff_test", self.st["payoff"])[f"D0|{a['name']}"]["counts"]
        for a in list_panel():
            got[a["name"]] = self.st["list_panel"][f"D0|{a['name']}"]["counts"]
        bad = []
        for name, c in got.items():
            exp = {}
            for f in FOLDS:
                for k, v in ref["by_seed"][str(4200 + f)][name].items():
                    exp[k] = exp.get(k, 0) + v
            diff = {k: (c.get(k, 0), v) for k, v in exp.items() if abs(c.get(k, 0) - v) > (1e-9 if k == "atk_R" else 0)}
            print(f"  G4 {name}：核對 {len(exp)} 項，不同 {len(diff)}")
            if diff or not exp:
                bad.append((name, dict(list(diff.items())[:5])))
        if bad:
            raise SystemExit(f"G4 ✗ {bad}；停止，請回報，勿調參數。")
        print("G4 ✓ Round 0（D0 × 初始攻擊者、乾淨）之計數等於獨立對照")
        self.st["G4"] = {"passed": True, "round0_ref": os.path.abspath(self.a.round0_ref)}
        self.save()

    def g4(self):
        if self.a.smoke:
            print("  （冒煙測試：只有 fold 0，G4 不適用，略過）" if not (HF and self.a.round0_ref) else "  （冒煙測試：G4 只核對 fold 0）")
            if not (HF and self.a.round0_ref):
                return
        if HF:
            return self.g4_hf()
        rq3 = json.load(open(os.path.join(SEV, "RQ3_decision_replay.json"), encoding="utf-8"))
        bad = []
        for a in self.st["A"][:3]:
            got = self.st.get("payoff_test", self.st["payoff"])[f"D0|{a['name']}"]["lure_rate_C_strict"]
            exp = rq3[f"uebound|{RQ3_NAME[(a['attack'], a['param'])]}|C_strict"]["lured_rate"]
            print(f"  G4 {a['name']}：誘導率 {got:.4%}（RQ3 {exp:.4%}）")
            if abs(got - exp) > 1e-12:
                bad.append(a["name"])
        # 乾淨（無攻擊）：D0 之誤拒須為 159／15,534（4.9.6）；D-30P：= 步 4 之 xApp 註記（E30 C-2）
        if _DSN in PHASE2:
            ann = [json.loads(l) for l in open(os.path.join(SEV, "xapp_trust_annotations_bound_all_uebound_strict_severity.jsonl"))]
            exp_clean = (sum(x["decision"] == "rejected" for x in ann), len(ann))
        else:
            exp_clean = (159, 15534)
        tot = {}
        for r in self.pool.map(_clean_job, range(8)):
            for k, v in r.items():
                tot[k] = tot.get(k, 0) + v
        print(f"  G4 乾淨 D0：rejected {tot['clean_rej']}／{tot['clean_n']}（期望 {exp_clean[0]}／{exp_clean[1]}）")
        if (tot["clean_rej"], tot["clean_n"]) != exp_clean:
            bad.append("clean")
        if bad:
            raise SystemExit(f"G4 ✗ {bad}；停止，請回報，勿調參數。")
        print("G4 ✓ Round 0（D0 × A0）重現第四章之誘導率（RQ3，C_strict）與乾淨誤拒；"
              "TPR 第四章無同口徑之數字，僅記錄")
        self.st["G4"] = {"passed": True, "clean": tot}
        self.save()

    def run(self):
        st, a = self.st, self.a
        if st["round"] == 0:
            self.fill_payoff()
            self.fill_panel()
            self.g4()
            A, B = self.matrices()
            s, t, how = solve(A, B)
            st["sigma"] = {"D": s.tolist(), "A": t.tolist(), "solver": how}
            st["round"] = 1
            self.save()
            print(f"Round 0：σ_D={np.round(s, 3).tolist()} σ_A={np.round(t, 3).tolist()}（{how}）")
        if a.g4_only:
            return
        while st["round"] <= self.a.max_rounds:
            r = st["round"]
            sig = st["sigma"]
            mdir = os.path.join(self.dir, "models", f"r{r}")
            dname, aname = f"D{r}", f"A{r}"
            dpaths = {str(f): os.path.join(mdir, f"{dname}_f{f}") for f in FOLDS}
            apaths = {str(f): os.path.join(mdir, f"{aname}_f{f}") for f in FOLDS}
            seed_of = lambda role, f: 100000 * a.train_seed + 1000 * r + 10 * f + (0 if role == "det" else 1)
            jobs = ([("det", f, st["A"], sig["A"], a.level, a.br_max, a.br_every, seed_of("det", f), dpaths[str(f)], a.det_mode, a.obs, a.nontrust_cap, a.v2)
                     for f in FOLDS]
                    + [("atk", f, st["D"], sig["D"], a.level, a.br_max, a.br_every, seed_of("atk", f), apaths[str(f)], "F", "base", None, a.v2) for f in FOLDS])
            t = time.time()
            self.pool.map(_train_job, jobs, chunksize=1)
            print(f"Round {r}：最佳回應訓練完成（{time.time() - t:.0f} s）")
            newD = {"name": dname, "kind": "maskppo", "paths": dpaths, "br_max": a.br_max, "br_every": a.br_every}
            if a.det_mode != "F":
                newD["det_mode"] = a.det_mode
            if a.obs == "plus":
                newD["obs"] = "plus"
            newA = {"name": aname, "kind": "ppo", "level": a.level, "paths": apaths, "br_max": a.br_max, "br_every": a.br_every}
            if not any(d["name"] == dname for d in st["D"]):
                st["D"].append(newD); st["A"].append(newA)
            self.save()
            self.fill_payoff()
            self.fill_panel()
            A, B = self.matrices()
            s_old, t_old = np.array(sig["D"]), np.array(sig["A"])
            nD, nA = len(s_old), len(t_old)
            uD = s_old @ A[:nD, :nA] @ t_old
            uA = s_old @ B[:nD, :nA] @ t_old
            gD = max(0.0, float(A[-1, :nA] @ t_old - uD))
            gA = max(0.0, float(s_old @ B[:nD, -1] - uA))
            nashconv = gD + gA
            s, t, how = solve(A, B)
            fb = [f for f in FOLDS if os.path.exists(dpaths[str(f)] + ".floor.json")]
            st["history"].append({"round": r, "gain_det": gD, "gain_atk": gA, "nashconv": nashconv,
                                  "sigma_prev": sig, "sigma_new": {"D": s.tolist(), "A": t.tolist(), "solver": how},
                                  "det_fallback_folds": fb, "det_adopted": len(FOLDS) - len(fb)})
            st["sigma"] = {"D": s.tolist(), "A": t.tolist(), "solver": how}
            st["round"] = r + 1
            self.save()
            print(f"Round {r}：NashConv = {nashconv:.4f}（偵測端增益 {gD:.4f}、攻擊者增益 {gA:.4f}）；"
                  f"新 σ_D={np.round(s, 3).tolist()} σ_A={np.round(t, 3).tolist()}")
            ok_round = not a.v2 or len(fb) <= len(FOLDS) // 4     # E30 v2 §V2-3：退回規則版之 fold > 1／4 之輪不算數
            if ok_round and "nashconv_round1" not in st:     # v2：基準 = 第一個算數輪之 NashConv（記其輪次）
                st["nashconv_round1"], st["nashconv_ref_round"] = nashconv, r
            if self.a.smoke:                                 # 冒煙測試：固定跑 2 輪以測試學過之對手，不套停止規則
                if r >= 2:
                    st["stop"] = "smoke: 2 rounds"; self.save(); break
                continue
            if not ok_round:
                print(f"Round {r}：{len(fb)}／{len(FOLDS)} fold 退回規則版 → 本輪不套停止規則")
                self.save()
                continue
            thr = REL_STOP * st["nashconv_round1"]
            if st["nashconv_round1"] == 0 or (r > st.get("nashconv_ref_round", 1) and nashconv <= thr):
                st["stop"] = f"NashConv {nashconv:.4f} ≤ {REL_STOP} × 第 1 輪 {st['nashconv_round1']:.4f}（round {r}）"
                self.save()
                break
        else:
            st["stop"] = f"達最大輪數 {self.a.max_rounds}"
        self.save()
        print("停止：", st["stop"])


def _clean_job(fold):
    G, E, ds = _W["G"], _W["E"], _W["ds"]
    sd = ds.get(ds.files[fold])
    ep = G.run_episode(G.Episode(sd, None), E.FloorDetector())
    return dict(ep.stats)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", choices=["O-full", "O-outcome"], required=True)
    ap.add_argument("--train-seed", type=int, choices=[0, 1, 2], required=True)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--br-max", type=int, default=BR_MAX)
    ap.add_argument("--br-every", type=int, default=BR_EVERY)
    ap.add_argument("--smoke", action="store_true", help="冒煙測試：只用 fold 0、輸出至 psro_smoke/；結果不得引用")
    ap.add_argument("--g4-only", action="store_true")
    ap.add_argument("--payoff-split", choices=["test", "train"], default="test",
                    help="選擇用報酬表之資料：test＝E19 原行為；train＝E30（測試 seed 只作評估，審稿 A2）")
    ap.add_argument("--max-rounds", type=int, default=MAX_ROUNDS, help="E19＝6；E30＝12")
    ap.add_argument("--obs", choices=["base", "plus"], default="base", help="plus = T⁺／TL⁺ 觀測組（d50ph 之 T／TL）")
    ap.add_argument("--round0-ref", default=None, help="d50ph 正式執行必填：ref_round0_d50ph.py 之輸出")
    ap.add_argument("--det-mode", choices=["F", "T", "TL"], default="F",
                    help="偵測端最佳回應之型態：F＝E19 之 V-escalate；T／TL＝E30 §2 動態門檻（須 --payoff-split train）")
    ap.add_argument("--nontrust-cap", type=float, default=None,
                    help="E30 §11（v1.5）：偵測端存檔另須乾淨不准入率 ≤ 規則版 ＋ 此容許差（主設定 0；敏感度 0.02）；只用於 d50ph")
    ap.add_argument("--v2", action="store_true",
                    help="E30 v2（E30_v2_spec.md）：偵測端訓練加兩個可用性限制項、選模改用驗證 seed、退回規則版之輪不觸發停止")
    args = ap.parse_args()
    if args.v2 and (not HF or args.payoff_split != "train" or args.nontrust_cap != 0):
        raise SystemExit("--v2 須 d50ph、--payoff-split train、--nontrust-cap 0")
    if args.nontrust_cap is not None and (not HF or args.nontrust_cap < 0):
        raise SystemExit("--nontrust-cap 只用於 d50ph，且須 ≥ 0")
    if (_DSN not in ("d30",) + PHASE2 and not HF) or os.environ.get("ZT_FUSION_ORDER") != "severity":
        raise SystemExit("須在 ZT_DATASET=d30／d30p 與 ZT_FUSION_ORDER=severity 下執行")
    if args.det_mode != "F" and args.payoff_split != "train":
        raise SystemExit("--det-mode T／TL 屬 E30，須 --payoff-split train")
    if HF:
        if os.environ.get("ZT_HF_FUSION") not in ("v2", "v21-dA0", "v21-dA1"):
            raise SystemExit("d50ph 須明示 ZT_HF_FUSION")
        if args.payoff_split != "train":
            raise SystemExit("d50ph 屬 E30：須 --payoff-split train")
        if not args.smoke and not args.round0_ref:
            raise SystemExit("d50ph 正式執行須 --round0-ref")
    if args.obs == "plus" and (not HF or args.det_mode == "F"):
        raise SystemExit("--obs plus 僅用於 d50ph 之 --det-mode T／TL")
    import importlib.metadata as md
    meta = {"git_commit": subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
            "packages": {p: md.version(p) for p in ("torch", "gymnasium", "stable-baselines3", "sb3-contrib", "numpy", "nashpy")},
            "hyperparameters": HP, "br_max": args.br_max, "br_every": args.br_every, "smoke": args.smoke, "stop_rule": f"NashConv <= {REL_STOP} x round-1 NashConv", "max_rounds": args.max_rounds, "payoff_split": args.payoff_split, "det_mode": args.det_mode,
            "dataset": _DSN, "delay_source": os.environ.get("ZT_DELAY_SOURCE", "cumulative"),
            "fusion": os.environ.get("ZT_HF_FUSION") if HF else None, "obs": args.obs, "attack_pool": "delay3 (E30 §2c)", "round0_ref": args.round0_ref,
            "nontrust_cap_tol": args.nontrust_cap, "v2": args.v2, "eta_v2": ETA_V2 if args.v2 else None}
    global FOLDS, OUT_BASE, DET_KEYS
    if args.payoff_split == "train":                        # E30 之 F、T、TL 一律以全部 (節點, 秒) 為 u_det 分母（審查意見 1）
        DET_KEYS = ("det_R_all", "det_n_all")
    if args.smoke:
        FOLDS, OUT_BASE = [0], OUT_BASE + "_smoke"
    else:
        assert args.br_max == BR_MAX and args.br_every == BR_EVERY, "正式執行須用定案之 BR_MAX／BR_EVERY"
    p = PSRO(args)
    p.st.setdefault("meta_runs", []).append(dict(meta, argv=sys.argv[1:], started=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))
    p.save()
    p.run()
    p.pool.close(); p.pool.join()


if __name__ == "__main__":
    main()
