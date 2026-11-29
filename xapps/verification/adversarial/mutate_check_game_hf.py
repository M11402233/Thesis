# -*- coding: utf-8 -*-
"""mutate_check_game_hf.py — check_game_hf 之反向測試：逐一植入缺陷，檢查須失敗（seed 4200、cell 2；ZT_HF_FUSION 指定之版本）。"""
import sys
import numpy as np
import game_core_hf as G
import check_game_hf as C

orig = {n: getattr(G.Episode, n) for n in ("annot", "floor_at", "det_reward", "end")}
orig_obs = G.attacker_obs


def m_annot(self, j):                       # 註記忽略 hold
    a = orig["annot"](self, j)
    if a["why"].startswith("hold"):
        a = dict(a, usage="admit")
    return a


def m_admit_held(self, j, s, h):            # hold 節點被當成可准入
    d, r, i = orig["floor_at"](self, j, s, h)
    return ("trusted", r, i) if d == "hold" else (d, r, i)


def m_hold_by_det(self, j, s, h):           # hold 集合隨偵測端門檻改變
    d, r, i = orig["floor_at"](self, j, s, h)
    return (i["own"], i["own_rid"], i) if d == "hold" and getattr(self, "det_mode", "F") != "F" else (d, r, i)


def m_obs(ep, level):                       # 攻擊者看到未發布判定
    saved = [(r, r["pub"]) for r in ep.atk_log]
    for r, _ in saved:
        r["pub"] = -1
    v = orig_obs(ep, level)
    for r, p in saved:
        r["pub"] = p
    return v


def m_stats(self):                          # 缺列未計入分母
    orig["end"](self)
    self.stats["det_n_all"] -= 1


def m_resmask(self, j, s, h):               # 殘差遮罩照抄自身遮罩
    d, r, i = orig["floor_at"](self, j, s, h)
    p = i["plus"]
    return d, r, dict(i, plus=(p[0], p[1], p[0], p[3]))


def m_outside(self):                        # 集合外列不記帳
    orig["end"](self)
    self.stats["outside_n"] = 0


CASES = [("註記忽略 hold", "Episode", "annot", m_annot), ("hold 可准入", "Episode", "floor_at", m_admit_held),
         ("hold 隨偵測端改變", "Episode", "floor_at", m_hold_by_det), ("未發布判定外洩", "mod", "attacker_obs", m_obs),
         ("分母少計", "Episode", "end", m_stats), ("殘差遮罩錯置", "Episode", "floor_at", m_resmask),
         ("集合外列漏記", "Episode", "end", m_outside)]
assert G.FUSION in ("v2", "v21-dA0", "v21-dA1")
C.DS_ = G.DataStore()
bad = 0
for name, where, attr, fn in CASES:
    tgt = G.Episode if where == "Episode" else G
    old = getattr(tgt, attr)
    setattr(tgt, attr, fn)
    try:
        C.task(("4207", [8], 7) if name == "集合外列漏記" else ("4200", [2], 0))
        print("未抓到：", name); bad += 1
    except (AssertionError, SystemExit) as e:
        print("抓到：", name, "→", str(e)[:100])
    except Exception as e:                  # 非預期之例外：不算抓到
        print("非檢查錯誤：", name, type(e).__name__, str(e)[:100]); bad += 1
    finally:
        setattr(tgt, attr, old)
sys.exit(1 if bad else 0)
