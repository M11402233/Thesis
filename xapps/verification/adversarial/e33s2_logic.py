# -*- coding: utf-8 -*-
"""e33s2_logic.py — E33 第二階段之選模、回退、同窗指標與判定（docs/thesis/E33_stage2_psro_spec.md）。
只用標準函式庫，不讀資料、不需 DRL 套件。"""
import hashlib
import statistics


def seed(fold, t, rnd, a, role):
    """工作種子；刻意不含臂名（兩臂同值，§2a）"""
    h = hashlib.sha256(f"E33S2|{fold}|{t}|{rnd}|{a}|{role}".encode()).digest()
    return int.from_bytes(h[:4], "little") % (2 ** 31)


def ratio(c, num, den):
    return c.get(num, 0) / c[den] if c.get(den) else 0.0


def weighted(rows):
    """rows = [(機率, 計數)] → 依機率加權之每步比率（先各對手算比率再加權，同 psro._val_score）"""
    assert rows and abs(sum(p for p, _ in rows) - 1) < 1e-9, [p for p, _ in rows]
    keys = {"score": ("det_R_all", "det_n_all"), "clean_rej": ("clean_rej", "clean_n"),
            "clean_nontrust": ("clean_nontrust", "clean_n"), "atk": ("atk_R", "atk_n")}
    return {k: sum(p * ratio(c, *kv) for p, c in rows) for k, kv in keys.items()}


TOL = 1e-12                                                  # 只吸收加權浮點誤差；容許差仍為 0


def eligible(m, d0):
    """兩項上限（容許差 0）；d0 含 "clean"（無攻擊重放）時，該部分亦須守住"""
    ok = m["clean_rej"] <= d0["clean_rej"] + TOL and m["clean_nontrust"] <= d0["clean_nontrust"] + TOL
    return ok and ("clean" not in d0 or eligible(m["clean"], d0["clean"]))


def pick_best(cands, d0):
    """cands = [(標籤, 指標)]，依優先序排列 → 合格者中 score 最高之索引（同分取前者）；無合格者 None"""
    el = [i for i, (_, m) in enumerate(cands) if eligible(m, d0)]
    return max(el, key=lambda i: (round(cands[i][1]["score"], 12), -i)) if el else None


def fallback(adopted, check):
    """adopted = 各輪採用之防禦（索引 = 輪）；check(desc) → 是否於本輪檢查下合格。
    自最近往前找第一個合格者；皆不合格 → None（＝D0）。回傳 (desc, 檢查紀錄)"""
    seen, log = {}, []
    for d in reversed(adopted):
        if d["name"] in seen:
            continue
        seen[d["name"]] = ok = bool(check(d))
        log.append({"name": d["name"], "ok": ok})
        if ok:
            return d, log
    return None, log


def common_lure(runs):
    """runs = {執行鍵: {(cell, k): 0|1}}（只列誘導機會窗）→ (共同窗, {執行鍵: 共同窗上之誘導率或 None})"""
    assert runs
    common = set.intersection(*(set(v) for v in runs.values()))
    return common, {r: (sum(v[w] for w in common) / len(common) if common else None) for r, v in runs.items()}


def arm_E(rates, support, n_exploit):
    """rates[(臂, 防禦名, 利用者種子)]；support = [(防禦名, 機率)] → (E = 各利用者種子之混合誘導率最大者, 個別值, 中位數)"""
    def one(arm, a):
        v = [(p, rates[(arm, d, a)]) for d, p in support]
        return None if any(x is None for _, x in v) else sum(p * x for p, x in v)

    def f(arm):
        each = [one(arm, a) for a in range(n_exploit)]
        if any(x is None for x in each):
            return {"E": None, "each": each, "median": None}
        return {"E": max(each), "each": each, "median": statistics.median(each)}
    return f


def verdict(per_seed, margin=0.01, need=7):
    """§5。per_seed[seed][臂] = {"ok": 兩上限是否守住, "E": 誘導率}；臂 ∈ L、R、D0（D0 恆合格）"""
    assert len(per_seed) == 8
    lb = rn = 0
    below = {"L": 0, "R": 0}
    for v in per_seed.values():
        L, R, D = v["L"], v["R"], v["D0"]
        assert all(x["E"] is not None for x in (L, R, D)), "E 缺值：停止回報"
        r_ref = R["E"] if R["ok"] else D["E"]
        lb += bool(L["ok"] and L["E"] < min(r_ref, D["E"]) - margin - TOL)
        rn += bool(R["ok"] and (not L["ok"] or R["E"] <= L["E"] + margin + TOL))
        for a, x in (("L", L), ("R", R)):
            below[a] += bool(x["ok"] and x["E"] < D["E"] - margin - TOL)
    text = "L 較難被利用" if lb >= need else "R 不比 L 易被利用" if rn >= need else "未能分辨"
    return {"verdict": text, "L_better_seeds": lb, "R_not_worse_seeds": rn, "below_D0_seeds": below,
            "no_arm_below_D0": all(n < need for n in below.values())}
