#!/usr/bin/env python3
"""simple_locate.py — E35 之簡單定位 B-last（規格 docs/thesis/E35_simple_locate_spec.md §2）。
少報之 UE：最近一筆換手事件（w ≤ k）之目的 cell；無則初始歸屬；再無則全部 hold。不等 k+1、不建候選集合。"""
import collections
import ho_fusion_v2 as V
import ho_fusion_v21 as W21

ALL = V.ALL


LAG = 0                                    # v1.1：B-last-lag1 只用 w ≤ k − 1 之事件（規格 §8）


def attribute_last(ev_x, k, ia, lag=None):
    lag = LAG if lag is None else lag
    past = [b for w, a, b in ev_x if w <= k - lag]
    if past:
        return past[-1], frozenset({past[-1]})
    if ia is not None:
        return ia, frozenset({ia})
    return None, ALL


def ci_scope_last(mm_lists, anchor, ev, k, init):
    union = set().union(*mm_lists.values()) if mm_lists else set()
    located, held = set(), set()
    d = collections.Counter()
    for i in union - anchor:
        located |= {c for c, s in mm_lists.items() if i in s}; d["extra"] += 1
    for i in anchor - union:
        ia = init[i][k] if i in init else None
        c, cand = attribute_last(ev.get(i, []), k, ia)
        if c is not None:
            located.add(c); d["missing_located"] += 1
        else:
            held |= cand; d["missing_unlocated"] += 1
    return located, held - located, d


def run_seed_last(D, scale, base, init, d2_policy="now"):
    """run_seed_v21 原樣執行，只把定位函式換成 ci_scope_last。"""
    orig = W21.ci_scope_v21
    W21.ci_scope_v21 = ci_scope_last
    try:
        return W21.run_seed_v21(D, scale, base, init, d2_policy)
    finally:
        W21.ci_scope_v21 = orig
