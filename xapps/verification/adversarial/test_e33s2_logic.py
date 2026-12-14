# -*- coding: utf-8 -*-
"""e33s2_logic 之單元測試（只用合成值；不讀任何資料或實驗輸出）。usage: python3 test_e33s2_logic.py"""
import e33s2_logic as L


def m(score=0.0, rej=0.01, nt=0.05):
    return {"score": score, "clean_rej": rej, "clean_nontrust": nt}


def test_seed():
    assert L.seed(0, 1, 2, 0, "atk") == L.seed(0, 1, 2, 0, "atk")
    s = {L.seed(f, t, r, a, role) for f in range(8) for t in range(3) for r in range(1, 7) for a in range(3) for role in ("atk", "exploit", "def")}
    assert len(s) == 8 * 3 * 6 * 3 * 3


def test_weighted():
    a = {"det_R_all": 1, "det_n_all": 10, "clean_rej": 0, "clean_n": 5, "clean_nontrust": 1}
    b = {"det_R_all": 90, "det_n_all": 100, "clean_rej": 2, "clean_n": 4, "clean_nontrust": 4, "atk_R": 1, "atk_n": 2}
    w = L.weighted([(0.25, a), (0.75, b)])
    assert abs(w["score"] - (0.25 * 0.1 + 0.75 * 0.9)) < 1e-12
    assert abs(w["clean_rej"] - 0.375) < 1e-12 and abs(w["atk"] - 0.375) < 1e-12


def test_pick():
    d0 = m()
    c = [("a", m(0.5, 0.02)), ("b", m(0.2)), ("c", m(0.3, 0.01, 0.05)), ("d", m(0.3)), ("e", m(0.9, 0.01, 0.0500001))]
    assert L.pick_best(c, d0) == 2                             # 超限者排除；同分取前
    assert L.pick_best([c[0], c[4]], d0) is None
    d0c = dict(m(), clean=m(rej=0.0, nt=0.02))
    assert L.eligible(dict(m(), clean=m(rej=0.0, nt=0.02)), d0c)
    assert not L.eligible(dict(m(), clean=m(rej=0.0, nt=0.03)), d0c)      # 攻擊下合格、無攻擊重放超限 → 不合格


def test_fallback():
    h = [{"name": "r0"}, {"name": "r1"}, {"name": "r1"}, {"name": "r3"}]
    got, log = L.fallback(h, lambda d: True)
    assert got["name"] == "r3" and len(log) == 1
    got, log = L.fallback(h, lambda d: d["name"] == "r0")
    assert got["name"] == "r0" and [x["name"] for x in log] == ["r3", "r1", "r0"]
    got, log = L.fallback(h, lambda d: False)
    assert got is None and len(log) == 3


def test_common_and_E():
    runs = {("L", "x", 0): {(1, 1): 1, (1, 2): 0, (1, 3): 1}, ("L", "x", 1): {(1, 1): 0, (1, 2): 0, (1, 9): 1},
            ("L", "y", 0): {(1, 1): 0, (1, 2): 1}, ("L", "y", 1): {(1, 1): 1, (1, 2): 1}}
    common, r = L.common_lure(runs)
    assert common == {(1, 1), (1, 2)} and r[("L", "x", 0)] == 0.5 and r[("L", "y", 1)] == 1.0
    e = L.arm_E(r, [("x", 0.5), ("y", 0.5)], 2)("L")
    assert e == {"E": 0.5, "each": [0.5, 0.5], "median": 0.5}
    _, r = L.common_lure({("D0", "D0", 0): {}, ("D0", "D0", 1): {(1, 1): 1}})
    assert L.arm_E(r, [("D0", 1.0)], 2)("D0")["E"] is None


def seeds(L_, R_, D_=(True, 0.5), n=8, other=None):
    f = lambda t: {a: {"ok": x[0], "E": x[1]} for a, x in zip(("L", "R", "D0"), t)}
    return {i: f((L_, R_, D_) if i < n else other) for i in range(8)}


def test_verdict():
    bad = ((False, 0.9), (False, 0.9), (True, 0.5))
    assert L.verdict(seeds((True, 0.3), (True, 0.4), n=7, other=bad))["verdict"] == "L 較難被利用"
    assert L.verdict(seeds((True, 0.3), (True, 0.4), n=6, other=bad))["verdict"] == "未能分辨"
    assert L.verdict(seeds((True, 0.39), (True, 0.40)))["verdict"] == "R 不比 L 易被利用"        # 差距恰 0.01 不算較好
    assert L.verdict(seeds((False, 0.0), (True, 0.8)))["verdict"] == "R 不比 L 易被利用"
    assert L.verdict(seeds((True, 0.3), (False, 0.0)))["verdict"] == "L 較難被利用"            # R 不合格 → 對 D0
    v = L.verdict(seeds((True, 0.495), (True, 0.495)))
    assert v["no_arm_below_D0"] and v["verdict"] == "R 不比 L 易被利用"
    assert L.verdict(seeds((False, 0.1), (False, 0.1)))["verdict"] == "未能分辨"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("passed", t.__name__)
    print(f"ALL {len(tests)} PASSED")
