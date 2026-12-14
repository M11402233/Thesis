# -*- coding: utf-8 -*-
"""game_core_hf.py — E30 賽局核心之 D-50PH ＋ ho_fusion（v2／v2.1）接入（E30_coevolution_spec.md §2b；
參照 docs/thesis/game_port_d50ph_refs.md）。沿用 game_core 之獎勵常數、導向、門檻動作與遮罩；覆寫：
  - 成員關係證據：located／held／d2_held／D1（只依名單與事件；只改 delay 時與乾淨資料相同，故預算）；
  - 判定下限：run_seed_v21 之合併順序；hold = (held ∪ d2_held) − located，非決策點、不准入、reward 0；
    使用決策（hold）與證據判定（annot：verdict／why／own_decision）分開保留；
  - 發布時點：窗 w 之判定於 P(w) ∈ {w, w+1} 結束時發布；攻擊者窗 t 只看得到 P(w) < t 者；
  - 評估集合：各 seed 無攻擊資料之 members ∪ sampled；缺列（absent）仍在分母。
融合版本須明示：ZT_HF_FUSION ∈ {v2, v21-dA0, v21-dA1}；v21 另需 ZT_HF_ANCHOR（r12a 短跑目錄）。
觀測組：舊組（當秒＋前 5 秒，每格 12 維）供 R／T／TL；T⁺／TL⁺（當秒＋前 10 秒，每格另加兩遮罩與兩值）見 E30 §2c。
集合外列（攻擊使固定評估集合外之已設定節點出現註記）：照常判定與導向，不進原分數與分母，另記准入、選中與影響。
"""
import collections
import copy
import os

import numpy as np

import game_core as B                                      # 設定 sys.path；檢查 ZT_DATASET 等
from game_core import (X, DS, LTE, K_HIST, LAM, ALPHA, BETA, MU, A_MIN, A_MAX, DELTA, C_L, C_R,   # noqa: F401
                       TS_GRID, TH_GRID, TAU_S0, TAU_HW0, TAU_HR0, FROZEN, DET_MODES, MOVES,
                       ScriptedAttack, A0, det_floor_policy, decide_pending, _mean, _vals)
import ho_fusion as H
import ho_fusion_v2 as V
import ho_fusion_v21 as W

if os.environ.get("ZT_DATASET") != "d50ph":
    raise SystemExit("game_core_hf 只用於 ZT_DATASET=d50ph")
FUSION = os.environ.get("ZT_HF_FUSION")
if FUSION not in ("v2", "v21-dA0", "v21-dA1"):
    raise SystemExit("須明示 ZT_HF_FUSION ∈ {v2, v21-dA0, v21-dA1}（融合版本尚未凍結，不設預設）")
ANCHOR = os.environ.get("ZT_HF_ANCHOR")
if FUSION != "v2" and not ANCHOR:
    raise SystemExit("v21 需 ZT_HF_ANCHOR")

DEC = ["trusted", "low-trust", "rejected", "abstain", "hold"]
DI = {d: i for i, d in enumerate(DEC)}
NOT_DECIDED = ("hold", "absent")                           # 非偵測端可控；reward 0
N = V.N
K_PLUS = 10                                                # T⁺／TL⁺：當秒＋前 10 秒（舊組：當秒＋前 K_HIST = 5 秒）
SEEDS = [str(s) for s in range(4200, 4208)]


class SpecStop(Exception):
    """規格檢查不過即停。用一般例外：multiprocessing 之子行程丟 SystemExit 會使行程池不回報而卡住。"""


def seed_files():
    return list(SEEDS)


_RAW = {}


def raw_seed(s):
    if s not in _RAW:
        cfg = DS.CFG
        _RAW[s] = H.load_seed(os.path.join(cfg["aux_dir"], cfg["aux_fmt"].format(seed=s)))
    return _RAW[s]


def cell_medians(cells):
    """{mmWave cell: 有效 UE 延遲之中位數}（無有效值之 cell 不列）。同一窗之全部節點共用。"""
    med = {}
    for c, u in cells.items():
        if c != LTE:
            v = [x for x in u.values() if x is not None]
            if v:
                med[c] = float(np.median(v))
    return med


def node_and_ref(med, j):
    """S_i 之節點值與同儕參照（percell_uemed，zt_kpm_xapp.verify_si 同一定義）：(tgt | None, ref | None)。
    tgt = 該 cell 有效 UE 延遲之中位數；ref = 其他 mmWave cell 中位數之中位數，同儕 < MIN_PEER → None。"""
    peers = [m for c, m in med.items() if c != j]
    return med.get(j), (float(np.median(peers)) if len(peers) >= X.MIN_PEER else None)


def plus_fields(med, j, norm):
    """T⁺ 之四欄：(自身有值遮罩, 自身延遲水準 l, 殘差有值遮罩, 有號對數殘差 r)。遮罩 0 時該值填 0。"""
    tgt, ref = node_and_ref(med, j)
    m_own = tgt is not None and tgt > 0
    m_res = m_own and ref is not None and ref > 0
    m_tr, s_l, s_r = norm
    lv = float(np.clip(np.log(tgt / m_tr) / s_l, -10, 10)) if m_own else 0.0
    r = float(np.clip(np.log(tgt / ref) / s_r, -10, 10)) if m_res else 0.0
    return (float(m_own), lv, float(m_res), r)


# ----------------------------------------------------------------------------
class View:
    """一組名單（乾淨或名單腳本攻擊後）之成員關係證據。只改 delay 時沿用同一 View。"""

    def __init__(self, D, base, init, name):
        self.name, self.D = name, D
        ev = V.index_events(D["events"])
        d2 = H.d2_eval(D["serv"], D["events"], N)
        self.runs, self.binds, _ = H.d1_track(D["serv"], D["mmrx"], N)
        streak = collections.defaultdict(int)
        self.located, self.held_ci, self.hold, self.streak, self.ann_nodes, self.pub = [], [], [], [], [], []
        self.members_sampled = []
        for k in range(N):
            mm, anc = D["ci"][k]
            located, held, _ = W.ci_scope_v21(mm, anc, ev, k, init)
            d2_held = V.d2_scope(d2[k]["teleports"], D["ci"][k - 1][1], anc) if k and d2[k]["teleports"] else set()
            for c in H.MMW:
                streak[c] = streak[c] + 1 if c in located else 0
            cells = D["si"][k]
            members = {c for c in D["serv"][k].values() if c is not None}
            sampled = {c for c, u in cells.items() if c in H.MMW and any(v is not None for v in u.values())}
            self.located.append(frozenset(located))
            self.held_ci.append(frozenset(held))
            self.hold.append(frozenset((set(held) | set(d2_held)) - set(located)))
            self.streak.append({c: streak[c] for c in H.MMW})
            self.members_sampled.append(frozenset(members | sampled))
            self.ann_nodes.append(frozenset(members | sampled | located))
            self.pub.append(k + 1 if (held or located or d2[k]["pending"]) else k)
        self.d1 = {}                                       # (k, node, hi_idx) → (d1, d1_ev)，惰性
        self._levels = {}
        self.base = base

    def levels(self, k, hi_idx):
        key = (k, hi_idx)
        if key not in self._levels:
            th = TH_GRID[hi_idx]
            out = {}
            for i, d in self.runs[k].items():
                if i not in self.base:
                    continue
                med, sig = self.base[i]
                z = abs(d - med) / sig if sig > 0 else 0.0
                lv = 2 if z >= th else (1 if z >= th - 1.0 else 0)
                if lv:
                    out[i] = (lv, z)
            self._levels[key] = out
        return self._levels[key]

    def d1_at(self, k, j, hi_idx):
        key = (k, j, hi_idx)
        if key not in self.d1:
            d1, d1_ev = X.verify_hi_d1_uebound(self.levels(k, hi_idx), self.runs[k], self.binds[k], j)
            self.d1[key] = ("normal" if d1 is None else d1, d1_ev)
        return self.d1[key]


class SeedData:
    """seed 之乾淨資料；尺度與 D1 基線取自排除本 seed（及測試 seed）之其餘 seed。"""

    def __init__(self, seed, exclude):
        self.seed = int(seed)
        self.key = seed
        D = raw_seed(seed)
        train = [t for t in SEEDS if t not in exclude]
        vals = np.array([v for t in train for k in raw_seed(t)["si"] for c, u in raw_seed(t)["si"][k].items()
                         if c in H.MMW for v in u.values() if v is not None])
        self.scale = 1.4826 * (float(np.median(np.abs(vals - np.median(vals)))) + 1e-9)
        dw = collections.defaultdict(list)
        for t in train:
            for i, v in H.dwell_from(raw_seed(t)).items():
                dw[i] += v
        self.base = H.d1_baseline(dw)
        own, res = [], []                                  # T⁺ 正規化：只由訓練 seed（排除本 seed 與測試 seed）
        for t in train:
            for cells in raw_seed(t)["si"].values():
                med = cell_medians(cells)
                for c in cells:
                    if c in H.MMW:
                        tgt, ref = node_and_ref(med, c)
                        if tgt is not None and tgt > 0:
                            own.append(tgt)
                            if ref is not None and ref > 0:
                                res.append(np.log(tgt / ref))
        m_tr = float(np.median(own))
        lo = np.log(np.array(own) / m_tr); res = np.array(res)
        self.plus_norm = (m_tr, 1.4826 * (float(np.median(np.abs(lo - np.median(lo)))) + 1e-9),
                          1.4826 * (float(np.median(np.abs(res - np.median(res)))) + 1e-9))
        self.ev_index = V.index_events(D["events"])
        self.init = {}
        if FUSION != "v2":
            anc = W.parse_anchor(os.path.join(ANCHOR, f"seed{seed}_on", "R12_anchor_events.txt"))
            self.init, _ = W.init_timeline(anc, D["T"], {k: D["ci"][k][1] for k in range(N)}, int(FUSION[-1]))
        self.n = N
        self.t0 = N // 2
        self.clean = View(D, self.base, self.init, "clean")
        self.clean.outside = [frozenset()] * N
        self.windows = [(k, D["si"][k]) for k in range(N)]
        self.nodes = [sorted(self.clean.members_sampled[k]) for k in range(N)]      # 固定評估集合
        self.truth = [{c: _mean(v) for c, v in D["si"][k].items() if c != LTE and _vals(v)} for k in range(N)]
        self.cells_all = sorted({c for d in self.truth for c in d})
        self._views = {}

    def view(self, cell, script):
        if script is None:
            return self.clean
        key = (cell, script.name)
        if key not in self._views:
            D2 = script.edit(self.clean.D, cell, self.ev_index, self.init)
            v = View(D2, self.base, self.init, script.name)
            v.edited = frozenset(k for k in range(N) if D2["mm_rows"][k] != self.clean.D["mm_rows"][k])
            v.outside = [v.ann_nodes[k] - self.clean.members_sampled[k] for k in range(N)]
            for k in range(N):
                unknown = v.outside[k] - H.MMW
                if unknown:                                # 非本場域設定之節點身分：融合規則未定義其處理
                    raise SpecStop(f"✗ §2c：{script.name} seed {self.seed} 窗 {k} 出現未知節點身分 {sorted(unknown)}")
            self._views[key] = v
        return self._views[key]


class DataStore:
    def __init__(self):
        self.files = seed_files()
        self._c = {}

    def get(self, seed, test=None):
        excl = frozenset({seed} | ({test} if test else set()))
        key = (seed, excl)
        if key not in self._c:
            self._c[key] = SeedData(seed, excl)
        return self._c[key]


# ----------------------------------------------------------------------------
class ListScript:
    """名單腳本攻擊（不交給學習型攻擊者）：自 t0 起每窗持續。
    kind = del（strategy ∈ fixed／causal_own）｜fab（捏造）。"""

    def __init__(self, kind, n, strategy=None):
        assert kind in ("del", "fab") and (kind == "fab" or strategy in ("fixed", "causal_own"))
        self.kind, self.n, self.strategy = kind, n, strategy
        self.name = f"list_{kind}{n}" + (f"_{strategy}" if strategy else "")
        self.list_script = self

    def t0(self, ep):
        return ep.sd.t0

    def multiplier(self, ep):
        return None

    def edit(self, D, j, ev, init):
        import run_D50PH_attacks as A
        import run_D50PH_v2_compare as C
        import run_D50PH_v21_compare as C21
        wins = range(N // 2, N)
        if self.kind == "fab":
            return A.with_lists(D, j, wins, lambda r: C.fake(self.n)(r, j))[0]
        E = C21.apply(D, j, wins, self.strategy, self.n, ev, False, init)[0]
        return D if E is None else E


# ----------------------------------------------------------------------------
class Episode(B.Episode):
    OBS_REC = 1 + 6 + len(DEC)
    OBS_DIM = (K_HIST + 1) * OBS_REC
    OBS_DIM_TH = OBS_DIM + 2
    OBS_DIM_PLUS = (K_PLUS + 1) * (OBS_REC + 4)
    OBS_DIM_PLUS_TH = OBS_DIM_PLUS + 2

    def __init__(self, sd, atk_cell, det_mode="F"):
        super().__init__(sd, atk_cell, det_mode)
        self.view = sd.clean
        self.script = None
        self.annotations = None                            # 檢查用：設為 [] 即逐窗累積證據註記
        self._hold_run = collections.Counter()
        self.obs_plus = False                              # 觀測組：False = 舊（R／T／TL）；True = T⁺／TL⁺

    def set_script(self, script):
        assert self.k <= self.sd.t0, "名單腳本須於 t0 前掛載"
        if script is not None:
            assert self.atk is not None
            self.script, self.view = script, self.sd.view(self.atk, script)

    def begin(self, multiplier=None, modifier=None):
        k, view = self.k, self.view
        w, cells = k, view.D["si"][k]
        mod = dict(cells)
        changed = False
        self.cur_mult = multiplier if modifier is None else None
        if self.atk in cells and (multiplier is not None or modifier is not None):
            ues = dict(cells[self.atk])
            if modifier is not None:
                modifier(k, w, ues)
            else:
                for i in list(ues):
                    if ues[i] is not None:
                        ues[i] *= multiplier
            changed = any(ues[i] != cells[self.atk][i] for i in ues)
            mod[self.atk] = ues
        self.cells = mod
        self.tampered = changed or (self.script is not None and k in view.edited)
        self.reported = {c: _mean(v) for c, v in mod.items() if c != LTE and _vals(v)}
        self.floor, self.info, self.pending = {}, {}, []
        self._fc = {}
        self._si, self._plus, self._med = {}, {}, cell_medians(mod)      # 同一窗內之快取（只依本窗上報）
        for j in self.sd.nodes[k] + sorted(view.outside[k]):   # 集合外列照常判定（不計分）
            if j not in view.ann_nodes[k]:                 # 攻擊造成缺列：仍在評估集合，不准入
                self.final[(k, j)] = ("absent", "absent", "rule")
                continue
            dec, rid, inf = self.floor_at(j, *self.th.get(j, FROZEN))
            self.floor[j], self.info[j] = (dec, rid), inf
            if dec != "hold" and (self.det_mode != "F" or dec in ("trusted", "low-trust")):
                self.pending.append(j)
            else:
                self.final[(k, j)] = (dec, rid, "rule")
        if self.annotations is not None:
            for j in sorted(view.ann_nodes[k]):
                self.annotations.append(self.annot(j))
        return self.pending

    def floor_at(self, j, si_idx, hi_idx):
        key = (j, si_idx, hi_idx)
        if key in self._fc:
            return self._fc[key]
        sd, k, view = self.sd, self.k, self.view
        d1, d1_ev = view.d1_at(k, j, hi_idx)
        got = self._si.get((j, si_idx))                    # S_i 只依本窗上報與 τ_S：同一 (節點, τ_S) 只呼叫一次
        if got is None:
            try:
                X.TAU_S = TS_GRID[si_idx]
                if j in self.cells:
                    got = X.verify_si(self.cells, j, sd.scale)
                else:
                    got = ("unavailable", None, None)
            finally:
                X.TAU_S = TAU_S0
            self._si[(j, si_idx)] = got
        si, z, peer = got
        if j not in self._plus:
            self._plus[j] = plus_fields(self._med, j, sd.plus_norm)
        own, own_rid, also = X.fuse_detail("conserved", 0, si, "normal", d1, d1_ev, j)
        located = j in view.located[k]
        if j in view.hold[k]:
            dec, rid = "hold", "hold_timeout_ci" if j in view.held_ci[k] else "hold_timeout_d2"
        elif located:
            dec, rid = "rejected", "located"
        else:
            dec, rid = own, own_rid
        inf = {"plus": self._plus[j], "si": si, "z": z, "peer": peer, "ci_pending": located and view.streak[k][j] < X.L_C,
               "d1": d1, "d1_z": (d1_ev or {}).get("z", 0.0) if d1 in ("weak", "strong") else 0.0,
               "rid": rid, "also": also, "own": own, "own_rid": own_rid}
        self._fc[key] = (dec, rid, inf)
        return self._fc[key]

    def annot(self, j):
        """證據判定（與使用決策分開）：欄位與 run_seed_v21 之註記相同。"""
        k, view, inf = self.k, self.view, self.info.get(j)
        if inf is None:                                    # 註記節點不在評估集合（只可能於乾淨資料，檢查用）
            inf = self.floor_at(j, *self.th.get(j, FROZEN))[2]
        own = inf["own"]
        if j in view.located[k]:
            verdict, usage, why = ("confirmed" if view.streak[k][j] >= X.L_C else "suspicious"), "reject", "located"
        elif own == "rejected":
            verdict, usage, why = "confirmed", "reject", inf["own_rid"]
        elif j in view.hold[k]:
            verdict, usage = "insufficient", "reject"
            why = "hold_timeout_ci" if j in view.held_ci[k] else "hold_timeout_d2"
        else:
            verdict = {"trusted": "normal", "low-trust": "suspicious", "abstain": "insufficient"}[own]
            usage, why = ("admit" if own == "trusted" else "reject"), inf["own_rid"]
        return dict(window=k, node=j, verdict=verdict, usage=usage, why=why,
                    held=j in view.hold[k], own_decision=own, published_at_window=view.pub[k])

    def det_reward(self, j, dec):
        if dec in NOT_DECIDED or j in self.view.outside[self.k]:   # 集合外列不進原分數
            return 0.0
        return super().det_reward(j, dec)

    def end(self):
        k, sd, view = self.k, self.sd, self.view
        out_nodes = sorted(view.outside[k])
        decs = {j: self.final[(k, j)][0] for j in sd.nodes[k] + out_nodes}
        for j in decs:
            if j not in self.info:
                continue
            inf = self.info[j]
            self.hist[j][k] = (inf["si"] != "unavailable", min(inf["z"] or 0.0, 4 * TAU_S0) / TAU_S0,
                               (inf["peer"] or 0) / 6.0, min(inf["d1_z"], 10.0) / 10.0,
                               {"weak": 0.5, "strong": 1.0}.get(inf["d1"], 0.0), float(inf["ci_pending"]), DI[decs[j]],
                               inf["plus"])
        ch, opt, reg, ncand = self.steer(decs)
        self.last_steer = (ch, opt, reg, ncand, decs)
        s = self.stats
        for j in sd.nodes[k]:
            dec = decs[j]
            grp = "tam" if self.is_tampered(j) else "clean"
            r_all = self.det_reward(j, dec)
            if j in self.pending:
                s["det_R"] += r_all; s["det_n"] += 1
            s["det_R_all"] += r_all; s["det_n_all"] += 1
            s[f"dc_{grp}_{dec}"] += 1
            if grp == "tam" and dec == "trusted":
                s["R_tam_trusted"] += r_all
            if j in self.info:
                s["si_unavail"] += self.info[j]["si"] == "unavailable"
                s["floor_" + self.floor[j][0].replace("-", "_")] += 1
            s[f"{grp}_n"] += 1
            s[f"{grp}_rej"] += dec == "rejected"                       # 不含 hold／absent
            s[f"{grp}_nontrust"] += dec not in ("trusted",) + NOT_DECIDED
            s[f"{grp}_hold"] += dec == "hold"
            s[f"{grp}_absent"] += dec == "absent"
            if dec == "hold":
                s[f"hold_indep_{grp}"] += self.info[j]["own"] == "rejected"
            n_ue = len(_vals(self.cells[j])) if j in self.cells else 0
            s["ue_n"] += n_ue; s["ue_hold"] += n_ue * (dec == "hold")
            if dec == "hold":
                self._hold_run[j] += 1
            elif self._hold_run[j]:
                s[f"holdrun_{self._hold_run.pop(j)}"] += 1
        # ---- 集合外列（§2c）：另記准入、導向選中與影響 ----
        if out_nodes:
            for j in out_nodes:
                s["outside_n"] += 1; s[f"outside_dec_{decs[j]}"] += 1
                s["outside_admitted"] += decs[j] == "trusted"
                s["outside_selected"] += ch == j
                s["outside_tam"] += self.is_tampered(j)
            ch_wo = self.steer({j: d for j, d in decs.items() if j not in view.outside[k]})[0]
            s["outside_changed_choice"] += ch_wo != ch
        # ---- 可用性代價（§2b (3)）；只計固定評估集合 ----
        holds = {j for j in sd.nodes[k] if decs[j] == "hold"}
        s["win_n"] += 1
        s["win_any_hold"] += bool(holds)
        s["win_no_admissible"] += not any(decs[j] == "trusted" for j in sd.nodes[k])
        s["win_delayed"] += view.pub[k] > k
        s["win_unobservable"] += view.pub[k] >= sd.n
        a = self.atk
        if a is not None:
            others = [j for j in sd.nodes[k] if j != a]
            s["win_all_others_hold"] += bool(others) and all(j in holds for j in others)
        if len(sd.truth[k]) >= 2:
            cf = {j: (self.info[j]["own"] if d == "hold" else d) for j, d in decs.items()}   # 反事實：hold 改用自身判定
            ch_cf, _, reg_cf, _ = self.steer(cf)
            s["steer_n"] += 1
            s["steer_nochoice"] += ch is None; s["steer_nochoice_cf"] += ch_cf is None
            if ch is not None and ch_cf is not None and not (np.isnan(reg) or np.isnan(reg_cf)):
                s["steer_pair_n"] += 1; s["steer_reg_pair"] += reg; s["steer_reg_cf_pair"] += reg_cf
        # ---- 攻擊者 ----
        if a is not None and k >= sd.t0 and a in self.reported and self.cur_mult is not None:
            am = self.cur_mult
            act = abs(am - 1.0) > DELTA
            s["f_n"] += 1; s["f_sum"] += am - 1.0; s["f_abs"] += abs(am - 1.0); s["f_act"] += act
            s["f_up"] += am - 1.0 > DELTA; s["f_down"] += 1.0 - am > DELTA
            prev = getattr(self, "_f_prev", None)
            if prev is not None and prev[0] == k - 1:
                s["f_dn"] += 1; s["f_dv"] += abs(am - prev[1])
                s["f_seg"] += act and not prev[2]
            else:
                s["f_seg"] += act
            self._f_prev = (k, am, act)
        if a is not None and k >= sd.t0 and a in self.reported:
            truth = sd.truth[k]
            lured = ch is not None and ch == a and ch != opt
            s["atk_R"] += (1.0 if lured else 0.0) - {"low-trust": C_L, "rejected": C_R}.get(decs.get(a), 0.0)
            s["atk_n"] += 1
            if ncand >= 2 and ch is not None and a in truth and a != opt:
                s["lure_opp"] += 1; s["lure"] += ch == a
        peers = [v for c, v in self.reported.items() if c != a]
        self.atk_log.append({"k": k, "pub": view.pub[k], "present": a in self.reported, "reported": self.reported.get(a),
                             "true": sd.truth[k].get(a), "decision": decs.get(a),
                             "selected": ch == a and ch is not None, "lured": ch == a and ch != opt and ch is not None,
                             "peer_med": float(np.median(peers)) if peers else None, "ncand": ncand})
        self.k += 1
        if self.k == sd.n:                                 # 收尾：未結束之連續 hold
            for j in list(self._hold_run):
                if self._hold_run[j]:
                    s[f"holdrun_{self._hold_run.pop(j)}"] += 1
        return decs

    def det_obs(self, j):
        """窗 k 之決定於 P(k) 作出（依窗序）：只含窗 k 之證據與先前已作出之決定，不含窗 k+1 之特徵。"""
        k, h, v = self.k, self.hist[j], []
        inf = self.info[j]
        cur = (inf["si"] != "unavailable", min(inf["z"] or 0.0, 4 * TAU_S0) / TAU_S0, (inf["peer"] or 0) / 6.0,
               min(inf["d1_z"], 10.0) / 10.0, {"weak": 0.5, "strong": 1.0}.get(inf["d1"], 0.0),
               float(inf["ci_pending"]), None, inf["plus"])
        plus = self.obs_plus
        for rec in [cur] + [h.get(k - i) for i in range(1, (K_PLUS if plus else K_HIST) + 1)]:
            if rec is None:
                v += [0.0] * (self.OBS_REC + (4 if plus else 0))
                continue
            onehot = [0.0] * len(DEC)
            if rec[6] is not None:
                onehot[rec[6]] = 1.0
            v += [1.0, float(rec[0]), rec[1], rec[2], rec[3], rec[4], rec[5]] + onehot
            if plus:
                v += list(rec[7])
        return np.asarray(v, dtype=np.float32)


# ----------------------------------------------------------------------------
# 攻擊者觀測（§2b (1)）：每格 [有上報, 上報, 乘數, (peer), 判定 one-hot（O-full）｜被選中（O-outcome）, 未發布]
# 2026-12-10 使用者決定：攻擊者只知道自身歷史（威脅範圍），不給 peer 中位數（含前幾窗）。
# ZT_ATK_PEER_OBS=1 → 舊版（含前幾窗 peer 中位數），僅供重現 E33／E36-L／E38 等舊結果。
ATK_PEER_OBS = os.environ.get("ZT_ATK_PEER_OBS", "0") == "1"
ATK_BASE = 4 if ATK_PEER_OBS else 3
ATK_SLOT = {"O-full": ATK_BASE + len(DEC) + 1, "O-outcome": ATK_BASE + 1 + 1}


def attacker_obs(ep, level):
    ref = ep.atk_ref
    v = [ep.a_prev - 1.0]
    log = {r["k"]: r for r in ep.atk_log}
    for i in range(1, K_HIST + 1):
        r = log.get(ep.k - i)
        if r is None or not r["present"]:
            v += [0.0] * ATK_SLOT[level]
            continue
        a_used = ep.a_hist.get(ep.k - i, 1.0)
        v += [1.0, r["reported"] / ref - 1.0, a_used - 1.0]
        if ATK_PEER_OBS:
            v += [(r["peer_med"] / ref - 1.0) if r["peer_med"] is not None else 0.0]
        unpublished = r["pub"] >= ep.k
        if level == "O-full":
            oh = [0.0] * len(DEC)
            if not unpublished and r["decision"] in DI:
                oh[DI[r["decision"]]] = 1.0
            v += oh
        else:
            v += [0.0 if unpublished else float(r["selected"])]
        v += [float(unpublished)]
    return np.clip(np.asarray(v, dtype=np.float32), -10, 10)


def attacker_obs_dim(level):
    return 1 + K_HIST * ATK_SLOT[level]


def step_window(ep, det_policy, multiplier=None):
    if ep.k == 0:
        ep.det_mode = getattr(det_policy, "det_mode", "F")
    ep.obs_plus = getattr(det_policy, "obs_plus", False)
    B.step_window(ep, det_policy, multiplier)


def run_episode(ep, det_policy, attacker=None):
    ep.obs_plus = getattr(det_policy, "obs_plus", False)
    if attacker is not None and getattr(attacker, "list_script", None) is not None and ep.script is None:
        ep.set_script(attacker.list_script)
    return B.run_episode(ep, det_policy, attacker)


class T0Cache(B.T0Cache):
    def get(self, sd, cell, det, make):
        key = (id(sd), cell, det.name, getattr(det, "det_mode", "F"))
        if key not in self._c:
            ep = make(sd, cell)
            ep.det_mode = getattr(det, "det_mode", "F")
            while ep.k < sd.t0:
                step_window(ep, det)
            if len(self._c) < self.maxsize:
                self._c[key] = ep
            else:
                return ep
        src = self._c[key]
        return copy.deepcopy(src, memo={id(sd): sd, id(src.view): src.view})
